import json
from datetime import UTC, datetime
from uuid import uuid4

from cortex.db.dashboard import (
    admin_stats,
    episode_extracted_text,
    record_discarded_activity,
    session_summary,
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
                        "entities": ["topic: test suite", "person: user0@example.test"],
                        "tier": "Tier-2 Inferred",
                        "confidence": "high",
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
