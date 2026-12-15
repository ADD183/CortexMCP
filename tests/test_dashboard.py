import json
from datetime import UTC, date, datetime
from uuid import uuid4

from cortex.db.dashboard import (
    admin_stats,
    episode_extracted_text,
    recent_user_episodes,
    record_discarded_activity,
    session_summary,
    user_day_summary,
    user_episodes_in_window,
    user_usage_patterns,
)


class DashboardDatabase:
    def __init__(self) -> None:
        self.executions = []
        self.session_id = uuid4()
        self.user_id = "aryan"
        self.timestamp = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)

    def rows(self, query: str, params=()):
        if "FROM pipeline_sessions" in query and "SELECT id, started_at" in query:
            return [(self.session_id, self.timestamp, None, "stopped")]
        if "FROM episodes" in query and "summary_text" in query:
            return [
                (
                    1,
                    self.timestamp,
                    "Visual Studio Code",
                    "github.com",
                    "Reviewed user0@example.test and updated safe tests.",
                    ["test suite"],
                    120,
                    {
                        "intent": "Review user0@example.test changes",
                        "summary": "Reviewed user0@example.test changes",
                        "entities": ["topic: test suite", "person: user0@example.test"],
                        "tier": "Tier-2 Inferred",
                        "confidence": "high",
                        "evidence": {"frame_ids": [11]},
                    },
                    2,
                    "stored",
                    None,
                )
            ]
        if "FROM discarded_activity" in query:
            return [(2, self.timestamp, "domain")]
        if "FROM users" in query:
            return [("aryan", "Aryan Dhamdhere", "Backend Developer")]
        if "SELECT user_id, COALESCE" in query:
            assert "user_id IS NOT NULL" in query
            return [
                ("aryan", "github.com", 2, 360, 3),
                ("aryan", "Visual Studio Code", 1, 120, 1),
            ]
        if "SELECT DISTINCT ON (user_id)" in query:
            return [("aryan", self.session_id, self.timestamp, "stopped")]
        return []

    def execute(self, query: str, params=()):
        self.executions.append((query, params))


def test_session_summary_returns_only_safe_fields_and_exclusion_reason() -> None:
    database = DashboardDatabase()

    result = session_summary(database, database.user_id, database.session_id)

    assert result is not None
    assert len(result["episodes"]) == 2
    assert result["episodes"][0]["status"] == "stored"
    assert "user0@example.test" not in json.dumps(result, default=str)
    assert result["episodes"][0]["tier2_summary"] == "Reviewed [REDACTED] changes"
    assert result["episodes"][0]["evidence_frame_ids"] == [11]
    assert result["episodes"][1]["status"] == "discarded"
    assert result["episodes"][1]["discard_reason"] == "Excluded domain"
    assert result["gist_per_app_website"][0]["visits"] == 1
    assert result["gist_per_app_website"][0]["gist"].endswith(".")


def test_episode_extracted_text_is_scoped_and_redacted() -> None:
    session_id = uuid4()
    timestamp = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)

    class TextDatabase:
        query = ""
        params = ()

        def rows(self, query: str, params=()):
            self.query = query
            self.params = params
            return [
                (timestamp, "Reviewed user0@example.test implementation"),
                (timestamp, "Updated tests"),
            ]

    database = TextDatabase()
    result = episode_extracted_text(database, "aryan", session_id, 7)

    assert result == [
        {"captured_at": timestamp, "text": "Reviewed [REDACTED] implementation"},
        {"captured_at": timestamp, "text": "Updated tests"},
    ]
    assert database.params == (7, "aryan", session_id)
    assert "e.id = %s" in database.query
    assert "e.user_id = %s" in database.query
    assert "e.session_id = %s" in database.query
    assert "f.id = ANY(e.frame_ids)" in database.query
    assert "f.user_id = e.user_id" in database.query
    assert "f.session_id = e.session_id" in database.query


def test_recent_user_episodes_are_scoped_limited_and_redacted() -> None:
    timestamp = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)

    class ContextDatabase:
        query = ""
        params = ()

        def rows(self, query: str, params=()):
            self.query = query
            self.params = params
            return [
                (
                    7,
                    timestamp,
                    "Visual Studio Code",
                    "github.com",
                    "Reviewed user0@example.test changes",
                    ["pull request"],
                    120,
                    {
                        "tier": "Tier-2 Inferred",
                        "intent": "Review user0@example.test changes",
                        "summary": "Reviewed user0@example.test changes",
                        "confidence": "high",
                        "evidence": {"frame_ids": [11]},
                    },
                    1,
                    "stored",
                    None,
                )
            ]

    database = ContextDatabase()
    result = recent_user_episodes(database, "aryan", 2, 26)

    assert database.params == ("aryan", 2, 26)
    assert "WHERE user_id = %s" in database.query
    assert "status = 'stored'" in database.query
    assert "LIMIT %s" in database.query
    assert result[0]["action_summary"] == "Reviewed [REDACTED] changes"
    assert result[0]["tier2_summary"] == "Reviewed [REDACTED] changes"


def test_user_episodes_in_window_parameterizes_filters_and_redacts() -> None:
    start_time = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
    end_time = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)

    class ActivityDatabase:
        query = ""
        params = ()

        def rows(self, query: str, params=()):
            self.query = query
            self.params = params
            return [
                (
                    7,
                    start_time,
                    "Visual Studio Code",
                    "github.com",
                    "Reviewed user0@example.test changes",
                    ["pull request"],
                    120,
                    {},
                    1,
                    "stored",
                    None,
                )
            ]

    database = ActivityDatabase()
    result = user_episodes_in_window(
        database,
        "aryan",
        start_time,
        end_time,
        "Visual Studio",
        51,
    )

    assert database.params == (
        "aryan",
        start_time,
        end_time,
        "Visual Studio",
        "Visual Studio",
        51,
    )
    assert "started_at >= %s" in database.query
    assert "started_at < %s" in database.query
    assert "position(lower(%s) in lower(app_name)) > 0" in database.query
    assert result[0]["action_summary"] == "Reviewed [REDACTED] changes"


def test_user_day_summary_uses_utc_boundaries_and_limits_groups() -> None:
    calls = []

    class DayDatabase:
        def rows(self, query: str, params=()):
            calls.append((query, params))
            if "SELECT COUNT(*)" in query:
                return [(3, 450, 4)]
            return [
                ("Visual Studio Code", None, 2, 300, 3),
                ("Google Chrome", "github.com", 1, 150, 1),
            ]

    result = user_day_summary(
        DayDatabase(),
        "aryan",
        date(2026, 12, 4),
        group_limit=1,
    )

    start_time = datetime(2026, 12, 4, 0, 0, tzinfo=UTC)
    end_time = datetime(2026, 12, 5, 0, 0, tzinfo=UTC)
    assert calls[0][1] == ("aryan", start_time, end_time)
    assert calls[1][1] == ("aryan", start_time, end_time, 2)
    assert result == {
        "day": "2026-12-04",
        "timezone": "UTC",
        "episode_count": 3,
        "active_time_seconds": 450,
        "redactions_applied": 4,
        "activities": [
            {
                "app": "Visual Studio Code",
                "website": None,
                "episode_count": 2,
                "active_time_seconds": 300,
                "redactions_applied": 3,
            }
        ],
        "has_more_activities": True,
    }


def test_user_usage_patterns_are_scoped_repeated_and_ordered() -> None:
    class PatternDatabase:
        query = ""
        params = ()

        def rows(self, query: str, params=()):
            self.query = query
            self.params = params
            return [
                ("Visual Studio Code", None, 4, 3, 600),
                ("Google Chrome", "github.com", 2, 2, 240),
            ]

    database = PatternDatabase()
    result = user_usage_patterns(database, "aryan", 7, 11)

    assert database.params == ("aryan", 7, 11)
    assert "WHERE user_id = %s" in database.query
    assert "status = 'stored'" in database.query
    assert "HAVING COUNT(*) >= 2" in database.query
    assert "LIMIT %s" in database.query
    assert result == [
        {
            "app": "Visual Studio Code",
            "website": None,
            "episode_count": 4,
            "active_days": 3,
            "active_time_seconds": 600,
        },
        {
            "app": "Google Chrome",
            "website": "github.com",
            "episode_count": 2,
            "active_days": 2,
            "active_time_seconds": 240,
        },
    ]


def test_admin_stats_aggregates_safe_usage_metrics() -> None:
    result = admin_stats(DashboardDatabase())

    assert result["total_users"] == 1
    assert result["total_episodes"] == 3
    assert result["total_active_time_seconds"] == 480
    assert result["total_redactions_applied"] == 4
    assert result["raw_screenshots_retained"] == 0
    user = result["per_user"][0]
    assert user["most_used_app_site"] == "github.com"
    assert user["top_by_visits"][0]["visits"] == 2


def test_discarded_activity_persists_only_allowlisted_reason() -> None:
    database = DashboardDatabase()

    record_discarded_activity(
        database,
        "aryan",
        database.session_id,
        "user0@example.test",
    )

    query, params = database.executions[0]
    assert "INSERT INTO discarded_activity" in query
    assert params == ("aryan", database.session_id, "domain")
