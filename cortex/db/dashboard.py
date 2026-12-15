from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Protocol
from uuid import UUID

from cortex.compile.episodes import compile_episodes
from cortex.compile.runner import load_frames
from cortex.privacy.redaction import redact_sensitive_text


class DashboardDatabase(Protocol):
    def rows(
        self,
        query: str,
        params: tuple[object, ...] = (),
    ) -> list[tuple[Any, ...]]:
        """Read safe dashboard data."""

    def execute(
        self,
        query: str,
        params: tuple[object, ...] = (),
    ) -> Any:
        """Write dashboard metadata."""


def list_users(database: DashboardDatabase) -> list[dict[str, str]]:
    return [
        {"id": row[0], "name": row[1], "role": row[2], "initials": row[3]}
        for row in database.rows(
            "SELECT id, name, role, initials FROM users ORDER BY name"
        )
    ]


def list_user_sessions(
    database: DashboardDatabase,
    user_id: str,
) -> list[dict[str, Any]]:
    return [
        {
            "session_id": str(row[0]),
            "started_at": row[1],
            "stopped_at": row[2],
            "status": row[3],
            "episode_count": int(row[4]),
            "active_time_seconds": int(row[5]),
            "is_seeded": bool(row[6]),
        }
        for row in database.rows(
            """
            SELECT s.id, s.started_at, s.stopped_at, s.status,
                   COUNT(e.id) FILTER (WHERE e.status = 'stored'),
                   COALESCE(
                       SUM(e.duration_seconds) FILTER (WHERE e.status = 'stored'),
                       0
                   ),
                   s.is_seeded
            FROM pipeline_sessions AS s
            LEFT JOIN episodes AS e
              ON e.session_id = s.id AND e.user_id = s.user_id
            WHERE s.user_id = %s
            GROUP BY s.id
            ORDER BY s.started_at DESC
            """,
            (user_id,),
        )
    ]


def live_episode_count(
    database: DashboardDatabase,
    session_id: UUID,
) -> int:
    return len(compile_episodes(load_frames(database, session_id)))


def episode_extracted_text(
    database: DashboardDatabase,
    user_id: str,
    session_id: UUID,
    episode_id: int,
) -> list[dict[str, Any]] | None:
    rows = database.rows(
        """
        SELECT f.captured_at, f.redacted_text
        FROM episodes AS e
        LEFT JOIN frames AS f
          ON f.id = ANY(e.frame_ids)
         AND f.user_id = e.user_id
         AND f.session_id = e.session_id
        WHERE e.id = %s
          AND e.user_id = %s
          AND e.session_id = %s
          AND e.status = 'stored'
        ORDER BY f.captured_at, f.id
        """,
        (episode_id, user_id, session_id),
    )
    if not rows:
        return None
    return [
        {
            "captured_at": row[0],
            "text": _safe_text(str(row[1])),
        }
        for row in rows
        if row[0] is not None and row[1]
    ]


def recent_user_episodes(
    database: DashboardDatabase,
    user_id: str,
    hours: float,
    limit: int,
) -> list[dict[str, Any]]:
    rows = database.rows(
        """
        SELECT id, started_at, app_name, site, summary_text, page_labels,
               duration_seconds, inferred, redactions_applied, status,
               discard_reason
        FROM episodes
        WHERE user_id = %s
          AND status = 'stored'
          AND started_at >= NOW() - (%s * INTERVAL '1 hour')
        ORDER BY started_at DESC, id DESC
        LIMIT %s
        """,
        (user_id, hours, limit),
    )
    return [_episode_response(row) for row in rows]


def user_episodes_in_window(
    database: DashboardDatabase,
    user_id: str,
    start_time: datetime,
    end_time: datetime,
    app_filter: str | None,
    limit: int,
) -> list[dict[str, Any]]:
    rows = database.rows(
        """
        SELECT id, started_at, app_name, site, summary_text, page_labels,
               duration_seconds, inferred, redactions_applied, status,
               discard_reason
        FROM episodes
        WHERE user_id = %s
          AND status = 'stored'
          AND started_at >= %s
          AND started_at < %s
          AND (
              %s IS NULL
              OR position(lower(%s) in lower(app_name)) > 0
          )
        ORDER BY started_at DESC, id DESC
        LIMIT %s
        """,
        (
            user_id,
            start_time,
            end_time,
            app_filter,
            app_filter,
            limit,
        ),
    )
    return [_episode_response(row) for row in rows]


def user_day_summary(
    database: DashboardDatabase,
    user_id: str,
    day: date,
    group_limit: int = 20,
) -> dict[str, Any]:
    start_time = datetime.combine(day, time.min, tzinfo=UTC)
    end_time = start_time + timedelta(days=1)
    totals = database.rows(
        """
        SELECT COUNT(*),
               COALESCE(SUM(duration_seconds), 0),
               COALESCE(SUM(redactions_applied), 0)
        FROM episodes
        WHERE user_id = %s
          AND status = 'stored'
          AND started_at >= %s
          AND started_at < %s
        """,
        (user_id, start_time, end_time),
    )
    grouped = database.rows(
        """
        SELECT app_name, site, COUNT(*),
               COALESCE(SUM(duration_seconds), 0),
               COALESCE(SUM(redactions_applied), 0)
        FROM episodes
        WHERE user_id = %s
          AND status = 'stored'
          AND started_at >= %s
          AND started_at < %s
        GROUP BY app_name, site
        ORDER BY SUM(duration_seconds) DESC, COUNT(*) DESC, app_name, site
        LIMIT %s
        """,
        (user_id, start_time, end_time, group_limit + 1),
    )
    total_episodes, active_seconds, redactions_applied = (
        totals[0] if totals else (0, 0, 0)
    )
    return {
        "day": day.isoformat(),
        "timezone": "UTC",
        "episode_count": int(total_episodes),
        "active_time_seconds": int(active_seconds),
        "redactions_applied": int(redactions_applied),
        "activities": [
            {
                "app": _safe_text(str(row[0])),
                "website": _safe_text(str(row[1])) if row[1] else None,
                "episode_count": int(row[2]),
                "active_time_seconds": int(row[3]),
                "redactions_applied": int(row[4]),
            }
            for row in grouped[:group_limit]
        ],
        "has_more_activities": len(grouped) > group_limit,
    }


def user_usage_patterns(
    database: DashboardDatabase,
    user_id: str,
    days: int,
    limit: int,
) -> list[dict[str, Any]]:
    rows = database.rows(
        """
        SELECT app_name, site, COUNT(*),
               COUNT(DISTINCT (started_at AT TIME ZONE 'UTC')::date),
               COALESCE(SUM(duration_seconds), 0)
        FROM episodes
        WHERE user_id = %s
          AND status = 'stored'
          AND started_at >= NOW() - (%s * INTERVAL '1 day')
        GROUP BY app_name, site
        HAVING COUNT(*) >= 2
        ORDER BY COUNT(*) DESC,
                 COUNT(DISTINCT (started_at AT TIME ZONE 'UTC')::date) DESC,
                 SUM(duration_seconds) DESC,
                 app_name,
                 site
        LIMIT %s
        """,
        (user_id, days, limit),
    )
    return [
        {
            "app": _safe_text(str(row[0])),
            "website": _safe_text(str(row[1])) if row[1] else None,
            "episode_count": int(row[2]),
            "active_days": int(row[3]),
            "active_time_seconds": int(row[4]),
        }
        for row in rows
    ]


def session_summary(
    database: DashboardDatabase,
    user_id: str,
    session_id: UUID,
) -> dict[str, Any] | None:
    session = database.rows(
        """
        SELECT id, started_at, stopped_at, status
        FROM pipeline_sessions
        WHERE id = %s AND user_id = %s
        """,
        (session_id, user_id),
    )
    if not session:
        return None

    episode_rows = database.rows(
        """
        SELECT id, started_at, app_name, site, summary_text, page_labels,
               duration_seconds, inferred, redactions_applied, status,
               discard_reason
        FROM episodes
        WHERE session_id = %s AND user_id = %s
        ORDER BY started_at DESC, id DESC
        """,
        (session_id, user_id),
    )
    episodes = [_episode_response(row) for row in episode_rows]

    discard_rows = database.rows(
        """
        SELECT id, occurred_at, reason
        FROM discarded_activity
        WHERE session_id = %s AND user_id = %s
        ORDER BY occurred_at DESC, id DESC
        """,
        (session_id, user_id),
    )
    episodes.extend(
        {
            "id": f"discarded-{row[0]}",
            "time": row[1],
            "app": "Excluded activity",
            "website": None,
            "intent": "Privacy exclusion",
            "action_summary": (
                "Activity was excluded before screenshot capture; no content was retained."
            ),
            "entities": [],
            "duration_seconds": 0,
            "tier": "Tier-1 Measured",
            "confidence": None,
            "redactions_applied": 0,
            "status": "discarded",
            "discard_reason": _safe_reason(row[2]),
        }
        for row in discard_rows
    )
    episodes.sort(key=lambda item: item["time"], reverse=True)

    stored_episodes = [item for item in episodes if item["status"] == "stored"]
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in stored_episodes:
        grouped[item["website"] or item["app"]].append(item)

    gists = []
    for name, items in sorted(grouped.items()):
        total_seconds = sum(item["duration_seconds"] for item in items)
        distinct_summaries = list(dict.fromkeys(
            item["action_summary"] for item in items if item["action_summary"]
        ))
        gist_text = "; ".join(
            summary.rstrip(".!?") for summary in distinct_summaries[:3]
        )
        if gist_text:
            gist_text += "."
        gists.append(
            {
                "app_site": name,
                "visits": len(items),
                "total_time_seconds": total_seconds,
                "gist": gist_text,
            }
        )

    return {
        "session": {
            "session_id": str(session[0][0]),
            "started_at": session[0][1],
            "stopped_at": session[0][2],
            "status": session[0][3],
        },
        "episodes": episodes,
        "gist_per_app_website": gists,
    }


def admin_stats(database: DashboardDatabase) -> dict[str, Any]:
    users = database.rows(
        """
        SELECT id, name, role
        FROM users
        ORDER BY name
        """
    )
    usage_rows = database.rows(
        """
        SELECT user_id, COALESCE(NULLIF(site, ''), app_name) AS app_site,
               COUNT(*) AS visits,
               COALESCE(SUM(duration_seconds), 0) AS total_seconds,
               COALESCE(SUM(redactions_applied), 0) AS redactions
        FROM episodes
        WHERE user_id IS NOT NULL AND status = 'stored'
        GROUP BY user_id, COALESCE(NULLIF(site, ''), app_name)
        """
    )
    last_sessions = {
        row[0]: {
            "session_id": str(row[1]),
            "started_at": row[2],
            "status": row[3],
        }
        for row in database.rows(
            """
            SELECT DISTINCT ON (user_id) user_id, id, started_at, status
            FROM pipeline_sessions
            ORDER BY user_id, started_at DESC
            """
        )
    }

    usage_by_user: dict[str, list[dict[str, Any]]] = defaultdict(list)
    overall: dict[str, dict[str, Any]] = {}
    for row in usage_rows:
        user_id, app_site, visits, total_seconds, redactions = row
        item = {
            "app_site": app_site,
            "visits": int(visits),
            "total_time_seconds": int(total_seconds),
            "redactions_applied": int(redactions),
        }
        usage_by_user[user_id].append(item)
        aggregate = overall.setdefault(
            app_site,
            {
                "app_site": app_site,
                "visits": 0,
                "total_time_seconds": 0,
            },
        )
        aggregate["visits"] += int(visits)
        aggregate["total_time_seconds"] += int(total_seconds)

    per_user = []
    for user_id, name, role in users:
        usage = usage_by_user.get(user_id, [])
        by_time = sorted(
            usage,
            key=lambda item: (
                -item["total_time_seconds"],
                -item["visits"],
                item["app_site"].casefold(),
            ),
        )
        by_visits = sorted(
            usage,
            key=lambda item: (
                -item["visits"],
                -item["total_time_seconds"],
                item["app_site"].casefold(),
            ),
        )
        last_session = last_sessions.get(user_id)
        per_user.append(
            {
                "user_id": user_id,
                "name": name,
                "role": role,
                "episodes": sum(item["visits"] for item in usage),
                "active_time_seconds": sum(
                    item["total_time_seconds"] for item in usage
                ),
                "redactions_applied": sum(
                    item["redactions_applied"] for item in usage
                ),
                "most_used_app_site": by_time[0]["app_site"] if by_time else None,
                "top_by_time": by_time[:5],
                "top_by_visits": by_visits[:5],
                "last_session": last_session,
            }
        )

    overall_by_time = sorted(
        overall.values(),
        key=lambda item: (
            -item["total_time_seconds"],
            -item["visits"],
            item["app_site"].casefold(),
        ),
    )
    total_episodes = sum(user["episodes"] for user in per_user)
    total_active_time = sum(user["active_time_seconds"] for user in per_user)
    total_redactions = sum(user["redactions_applied"] for user in per_user)
    return {
        "total_users": len(users),
        "total_episodes": total_episodes,
        "total_active_time_seconds": total_active_time,
        "total_redactions_applied": total_redactions,
        "raw_screenshots_retained": 0,
        "per_user": per_user,
        "overall_top_apps_sites": overall_by_time[:10],
        "overall_top_apps_sites_by_visits": sorted(
            overall.values(),
            key=lambda item: (
                -item["visits"],
                -item["total_time_seconds"],
                item["app_site"].casefold(),
            ),
        )[:10],
    }


def record_discarded_activity(
    database: DashboardDatabase,
    user_id: str | None,
    session_id: UUID | None,
    reason: str | None,
) -> None:
    if user_id is None or session_id is None or reason is None:
        return
    safe_reason = reason if reason in {
        "app",
        "domain",
        "private_mode",
        "title_keyword",
        "blocklist",
    } else "domain"
    database.execute(
        """
        INSERT INTO discarded_activity (user_id, session_id, reason)
        VALUES (%s, %s, %s)
        """,
        (user_id, session_id, safe_reason),
    )


def _episode_response(row: tuple[Any, ...]) -> dict[str, Any]:
    inferred = row[7] if isinstance(row[7], dict) else {}
    summary = _safe_text(row[4])
    page_labels = row[5] if isinstance(row[5], list) else []
    entities = inferred.get("entities")
    if not isinstance(entities, list):
        entities = [f"document: {_safe_text(label)}" for label in page_labels if label]
        if row[3]:
            entities.append(f"website: {_safe_text(row[3])}")
    safe_entities = [
        _safe_text(str(entity)) for entity in entities if isinstance(entity, str)
    ]
    app_name = _safe_text(str(row[2]))
    tier = inferred.get("tier")
    if tier not in {"Tier-1 Measured", "Tier-2 Inferred"}:
        tier = "Tier-1 Measured"
    confidence = inferred.get("confidence")
    if confidence not in {"high", "medium", "speculative"}:
        confidence = None
    intent = inferred.get("intent")
    if not isinstance(intent, str) or not intent.strip():
        intent = f"Activity in {app_name}"
    tier2_summary = inferred.get("summary")
    if not isinstance(tier2_summary, str) or not tier2_summary.strip():
        tier2_summary = None
    evidence = inferred.get("evidence")
    raw_evidence_ids = (
        evidence.get("frame_ids", []) if isinstance(evidence, dict) else []
    )
    evidence_frame_ids = (
        [
            frame_id
            for frame_id in raw_evidence_ids
            if type(frame_id) is int and frame_id > 0
        ]
        if isinstance(raw_evidence_ids, list)
        else []
    )
    return {
        "id": str(row[0]),
        "time": row[1],
        "app": app_name,
        "website": _safe_text(str(row[3])) if row[3] else None,
        "intent": _safe_text(intent),
        "tier2_summary": _safe_text(tier2_summary) if tier2_summary else None,
        "evidence_frame_ids": evidence_frame_ids,
        "action_summary": summary,
        "entities": safe_entities,
        "duration_seconds": int(row[6]),
        "tier": tier,
        "confidence": confidence if tier == "Tier-2 Inferred" else None,
        "redactions_applied": int(row[8]),
        "status": row[9],
        "discard_reason": _safe_text(str(row[10])) if row[10] else None,
    }


def _safe_text(value: str) -> str:
    return redact_sensitive_text(value).text.strip()


def _safe_reason(reason: str) -> str:
    labels = {
        "app": "Excluded app",
        "domain": "Excluded domain",
        "private_mode": "Private browsing window",
        "title_keyword": "Excluded title",
        "blocklist": "Blocked client or company",
    }
    return labels.get(reason, "Privacy exclusion")
