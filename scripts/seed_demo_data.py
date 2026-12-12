import argparse
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from cortex.config import get_settings
from cortex.db.postgres import PostgresDatabase

DEMO_SESSIONS = (
    {
        "user_id": "priya",
        "days_ago": 3,
        "duration_minutes": 74,
        "episodes": (
            ("Excel", "office.com", "Compared quarterly retention cohorts in a workbook.", "Customer retention", ("cohort analysis", "retention metrics"), 1180, 1),
            ("Chrome", "docs.python.org", "Checked pandas documentation for date grouping behavior.", "Data cleaning", ("pandas", "date grouping"), 640, 0),
            ("VS Code", "github.com", "Updated a safe aggregation helper and reviewed its tests.", "Analytics helper", ("aggregation", "unit tests"), 1720, 1),
            ("Notion", "notion.so", "Summarized the experiment methodology and next steps.", "Experiment notes", ("methodology", "next steps"), 900, 0),
        ),
    },
    {
        "user_id": "rohan",
        "days_ago": 2,
        "duration_minutes": 62,
        "episodes": (
            ("Figma", "figma.com", "Refined the onboarding flow and component spacing.", "Onboarding redesign", ("onboarding", "component library"), 1500, 1),
            ("Chrome", "material.io", "Reviewed accessibility guidance for form controls.", "Accessible forms", ("contrast", "form controls"), 750, 0),
            ("Slack", "slack.com", "Shared design feedback and confirmed review priorities.", "Design review", ("design feedback", "review priorities"), 480, 0),
            ("Figma", "figma.com", "Prepared a clickable prototype for the next usability check.", "Prototype review", ("prototype", "usability check"), 990, 1),
        ),
    },
    {
        "user_id": "sneha",
        "days_ago": 1,
        "duration_minutes": 93,
        "episodes": (
            ("Chrome", "arxiv.org", "Read recent papers on retrieval evaluation methods.", "Retrieval evaluation", ("retrieval", "evaluation methods"), 1680, 0),
            ("Notion", "notion.so", "Organized literature notes by research question.", "Literature review", ("research question", "literature notes"), 1020, 0),
            ("VS Code", "github.com", "Ran a local experiment and compared ranking metrics.", "Ranking experiment", ("ranking metrics", "local evaluation"), 1980, 1),
            ("Chrome", "scikit-learn.org", "Checked metric definitions before documenting results.", "Metric definitions", ("precision", "recall"), 900, 0),
        ),
    },
)


def _embedding() -> str:
    return "[" + ",".join("0" for _ in range(384)) + "]"


def seed(database_dsn: str, wipe: bool = False) -> int:
    database = PostgresDatabase(database_dsn)
    database.migrate()
    inserted_sessions = 0
    with psycopg.connect(database_dsn) as connection, connection.cursor() as cursor:
        if wipe:
            cursor.execute("DELETE FROM episodes WHERE is_seeded = TRUE")
            cursor.execute("DELETE FROM frames WHERE is_seeded = TRUE")
            cursor.execute(
                "DELETE FROM discarded_activity WHERE is_seeded = TRUE"
            )
            cursor.execute(
                "DELETE FROM pipeline_sessions WHERE is_seeded = TRUE"
            )
            return 0

        cursor.execute(
            "SELECT EXISTS (SELECT 1 FROM pipeline_sessions WHERE is_seeded = TRUE)"
        )
        if cursor.fetchone()[0]:
            return 0

        now = datetime.now(UTC)
        for demo_session in DEMO_SESSIONS:
            user_id = demo_session["user_id"]
            started_at = now - timedelta(
                days=demo_session["days_ago"],
                minutes=demo_session["duration_minutes"],
            )
            stopped_at = started_at + timedelta(
                minutes=demo_session["duration_minutes"]
            )
            session_id = uuid4()
            cursor.execute(
                """
                    INSERT INTO pipeline_sessions (
                        id, user_id, started_at, stopped_at, status,
                        episode_count, is_seeded
                    )
                    VALUES (%s, %s, %s, %s, 'stopped', %s, TRUE)
                    """,
                (
                    session_id,
                    user_id,
                    started_at,
                    stopped_at,
                    len(demo_session["episodes"]),
                ),
            )
            inserted_sessions += 1
            elapsed_minutes = 0
            for index, record in enumerate(demo_session["episodes"]):
                (
                    app_name,
                    site,
                    summary,
                    intent,
                    entities,
                    duration_seconds,
                    redactions_applied,
                ) = record
                episode_started = started_at + timedelta(
                    minutes=elapsed_minutes
                )
                episode_ended = episode_started + timedelta(
                    seconds=duration_seconds
                )
                elapsed_minutes += duration_seconds // 60
                inferred = {
                    "intent": intent,
                    "entities": [f"topic: {item}" for item in entities],
                    "tier": "Tier-2 Inferred",
                    "confidence": "high",
                }
                cursor.execute(
                    """
                        INSERT INTO episodes (
                            started_at, ended_at, app_name, window_title,
                            summary, summary_text, frame_ids, inferred, embedding,
                            site, page_labels, top_window_titles,
                            duration_seconds, evidence_from, evidence_to,
                            embedding_model, compile_key, user_id, session_id,
                            redactions_applied, status, is_seeded
                        )
                        VALUES (
                            %s, %s, %s, %s, %s, %s, '{}'::BIGINT[], %s,
                            %s::vector, %s, %s, %s, %s, NULL, NULL,
                            'demo-seed', %s, %s, %s, %s, 'stored', TRUE
                        )
                        """,
                    (
                        episode_started,
                        episode_ended,
                        app_name,
                        summary,
                        summary,
                        summary,
                        Jsonb(inferred),
                        _embedding(),
                        site,
                        list(entities),
                        [summary],
                        duration_seconds,
                        f"demo-seed:{session_id}:{index}",
                        user_id,
                        session_id,
                        redactions_applied,
                    ),
                )
    return inserted_sessions


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Insert or remove synthetic CortexMCP dashboard history."
    )
    parser.add_argument(
        "--wipe",
        action="store_true",
        help="remove only rows tagged as seeded demo data",
    )
    arguments = parser.parse_args()
    try:
        count = seed(get_settings().database_dsn, wipe=arguments.wipe)
    except (OSError, psycopg.Error, RuntimeError) as exc:
        parser.exit(1, f"Could not update demo data: {type(exc).__name__}\n")
    if arguments.wipe:
        print("Seeded demo data removed.")
    elif count:
        print(f"Inserted historical demo sessions for {count} users.")
    else:
        print("Seeded demo data already exists; use --wipe before reseeding.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
