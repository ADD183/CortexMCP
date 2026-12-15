import logging
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any

import psycopg
from mcp.server.fastmcp import FastMCP
from pydantic import Field

from cortex.config import get_settings
from cortex.db.dashboard import (
    recent_user_episodes,
    user_day_summary,
    user_episodes_in_window,
    user_usage_patterns,
)
from cortex.db.postgres import PostgresDatabase

mcp = FastMCP("CortexMCP")
_MAX_CONTEXT_EPISODES = 25
_MAX_ACTIVITY_EPISODES = 50
_MAX_ACTIVITY_DAYS = 7
_MAX_PATTERN_DAYS = 30
_MAX_PATTERNS = 20
_logger = logging.getLogger(__name__)


def _scoped_readonly_database() -> tuple[PostgresDatabase, str]:
    settings = get_settings()
    user_id = settings.mcp_user_id
    if user_id is None or not user_id.strip():
        raise RuntimeError(
            "Set CORTEX_MCP_USER_ID to one allowed profile before using MCP."
        )
    user_id = user_id.strip()
    database = PostgresDatabase(settings.database_readonly_dsn)
    try:
        if not database.rows("SELECT id FROM users WHERE id = %s", (user_id,)):
            raise RuntimeError("The configured MCP user profile was not found.")
    except psycopg.Error as exc:
        _logger.error(
            "MCP profile lookup failed",
            extra={"error": type(exc).__name__},
        )
        raise RuntimeError("Cortex activity data could not be read.") from exc
    return database, user_id


def _serialize_episodes(episodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            **episode,
            "time": episode["time"].isoformat(),
        }
        for episode in episodes
    ]


@mcp.tool()
def get_context(
    hours: Annotated[
        float,
        Field(gt=0, le=24, description="Look-back window in hours; maximum 24."),
    ] = 2.0,
) -> dict[str, Any]:
    """Get recent stored activity for the configured local profile.

    Returns redacted episode summaries, newest first, with at most 25 episodes.
    """
    database, user_id = _scoped_readonly_database()
    try:
        episodes = recent_user_episodes(
            database,
            user_id,
            hours,
            _MAX_CONTEXT_EPISODES + 1,
        )
    except psycopg.Error as exc:
        _logger.error(
            "MCP context query failed",
            extra={"error": type(exc).__name__},
        )
        raise RuntimeError("Cortex activity data could not be read.") from exc

    has_more = len(episodes) > _MAX_CONTEXT_EPISODES
    return {
        "hours": hours,
        "episodes": _serialize_episodes(episodes[:_MAX_CONTEXT_EPISODES]),
        "has_more": has_more,
    }


@mcp.tool()
def get_activity(
    start_time: Annotated[
        datetime,
        Field(description="Inclusive ISO 8601 timestamp with a timezone offset."),
    ],
    end_time: Annotated[
        datetime,
        Field(description="Exclusive ISO 8601 timestamp with a timezone offset."),
    ],
    app_filter: Annotated[
        str | None,
        Field(max_length=100, description="Optional case-insensitive app-name filter."),
    ] = None,
    limit: Annotated[
        int,
        Field(ge=1, le=_MAX_ACTIVITY_EPISODES, description="Maximum episodes to return."),
    ] = 25,
) -> dict[str, Any]:
    """Get redacted activity episodes within a bounded time window.

    The time window must be no longer than seven days. Results are newest first.
    """
    if start_time.tzinfo is None or start_time.utcoffset() is None:
        raise ValueError("start_time must include a timezone offset.")
    if end_time.tzinfo is None or end_time.utcoffset() is None:
        raise ValueError("end_time must include a timezone offset.")
    start_utc = start_time.astimezone(UTC)
    end_utc = end_time.astimezone(UTC)
    if end_utc <= start_utc:
        raise ValueError("end_time must be later than start_time.")
    if end_utc - start_utc > timedelta(days=_MAX_ACTIVITY_DAYS):
        raise ValueError("The activity window cannot exceed seven days.")
    if app_filter is not None and len(app_filter) > 100:
        raise ValueError("app_filter cannot exceed 100 characters.")
    normalized_app_filter = app_filter.strip() if app_filter else None
    normalized_app_filter = normalized_app_filter or None

    database, user_id = _scoped_readonly_database()
    try:
        episodes = user_episodes_in_window(
            database,
            user_id,
            start_utc,
            end_utc,
            normalized_app_filter,
            limit + 1,
        )
    except psycopg.Error as exc:
        _logger.error(
            "MCP activity query failed",
            extra={"error": type(exc).__name__},
        )
        raise RuntimeError("Cortex activity data could not be read.") from exc

    has_more = len(episodes) > limit
    return {
        "start_time": start_utc.isoformat(),
        "end_time": end_utc.isoformat(),
        "app_filter": normalized_app_filter,
        "episodes": _serialize_episodes(episodes[:limit]),
        "has_more": has_more,
    }


@mcp.tool()
def get_day_summary(
    day: Annotated[
        date,
        Field(description="Calendar date in YYYY-MM-DD format; interpreted as UTC."),
    ],
) -> dict[str, Any]:
    """Summarize stored activity for one UTC calendar day.

    Returns exact day totals and up to 20 app/site groups for the configured
    local profile.
    """
    database, user_id = _scoped_readonly_database()
    try:
        return user_day_summary(database, user_id, day)
    except psycopg.Error as exc:
        _logger.error(
            "MCP day summary query failed",
            extra={"error": type(exc).__name__},
        )
        raise RuntimeError("Cortex activity data could not be read.") from exc


@mcp.tool()
def get_patterns(
    days: Annotated[
        int,
        Field(
            ge=1,
            le=_MAX_PATTERN_DAYS,
            description="Rolling look-back period in days; maximum 30.",
        ),
    ] = 7,
    limit: Annotated[
        int,
        Field(
            ge=1,
            le=_MAX_PATTERNS,
            description="Maximum repeated app/site patterns to return.",
        ),
    ] = 10,
) -> dict[str, Any]:
    """Find repeated app/site usage for the configured local profile.

    Only app/site pairs with at least two stored episodes are included.
    """
    database, user_id = _scoped_readonly_database()
    try:
        patterns = user_usage_patterns(database, user_id, days, limit + 1)
    except psycopg.Error as exc:
        _logger.error(
            "MCP patterns query failed",
            extra={"error": type(exc).__name__},
        )
        raise RuntimeError("Cortex activity data could not be read.") from exc

    has_more = len(patterns) > limit
    return {
        "lookback_days": days,
        "timezone": "UTC",
        "patterns": patterns[:limit],
        "has_more": has_more,
    }


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
