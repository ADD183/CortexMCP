import argparse
import logging
import shutil
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import psycopg

from cortex.config import get_settings
from cortex.db.postgres import PostgresDatabase
from cortex.logging import configure_logging


def _check_ollama(url: str) -> tuple[bool, str]:
    try:
        with urlopen(f"{url.rstrip('/')}/api/tags", timeout=2) as response:
            return response.status == 200, f"reachable ({response.status})"
    except (URLError, TimeoutError, OSError) as exc:
        return False, f"unavailable: {exc}"


def _check_postgres(dsn: str) -> tuple[bool, str]:
    try:
        database = PostgresDatabase(dsn)
        with database.connect() as connection, connection.cursor() as cursor:
            cursor.execute(
                "SELECT EXISTS "
                "(SELECT 1 FROM pg_available_extensions "
                "WHERE name = 'vector')"
            )
            available = bool(cursor.fetchone()[0])
            if not available:
                return False, "connected, but pgvector is not installed"
        return True, "connected; pgvector is available"
    except psycopg.Error as exc:
        return False, f"unavailable: {exc}"


def doctor() -> int:
    settings = get_settings()
    checks = []

    postgres_ok, postgres_detail = _check_postgres(settings.database_dsn)
    checks.append(("PostgreSQL/pgvector", postgres_ok, postgres_detail))

    tesseract = shutil.which("tesseract")
    if settings.tesseract_cmd:
        tesseract = settings.tesseract_cmd
    checks.append(
        (
            "Tesseract",
            bool(tesseract),
            tesseract or "not found",
        )
    )

    ollama_ok, ollama_detail = _check_ollama(settings.ollama_url)
    checks.append(("Ollama", ollama_ok, ollama_detail))

    model_names = (settings.ollama_vision_model, settings.ollama_text_model)
    if ollama_ok:
        try:
            with urlopen(
                f"{settings.ollama_url.rstrip('/')}/api/tags", timeout=2
            ) as response:
                import json

                available = {
                    item["name"].split(":")[0]
                    for item in json.loads(response.read().decode("utf-8")).get(
                        "models", []
                    )
                }
                missing = [
                    name for name in model_names if name.split(":")[0] not in available
                ]
                checks.append(
                    (
                        "Ollama models",
                        not missing,
                        "available"
                        if not missing
                        else f"missing: {', '.join(missing)}",
                    )
                )
        except (URLError, OSError, TimeoutError, json.JSONDecodeError):
            checks.append(("Ollama models", False, "model list unavailable"))

    failed = False
    for name, ok, detail in checks:
        status = "OK" if ok else "FAIL"
        print(f"{status}: {name}: {detail}")
        failed = failed or not ok
    return 1 if failed else 0


def _parse_day(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("day must use YYYY-MM-DD") from exc


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("value must be a positive integer") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("value must be a positive integer")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cortex")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("doctor", help="check local dependencies")
    subparsers.add_parser("migrate", help="apply database migrations")
    subparsers.add_parser("mcp", help="start the local MCP server over stdio")
    seed_parser = subparsers.add_parser(
        "seed",
        help="insert deterministic synthetic frames",
    )
    seed_parser.add_argument("--count", type=int, default=25)
    record_parser = subparsers.add_parser("record", help="control the recorder")
    record_parser.add_argument("--stop", action="store_true")
    record_parser.add_argument("--status", action="store_true")
    subparsers.add_parser("consent", help="grant local capture consent")
    blocklist_parser = subparsers.add_parser(
        "blocklist",
        help="manage client/company names redacted from captured text",
    )
    blocklist_commands = blocklist_parser.add_subparsers(
        dest="blocklist_command",
        required=True,
    )
    blocklist_commands.add_parser("list", help="list blocked names")
    blocklist_add = blocklist_commands.add_parser("add", help="add a blocked name")
    blocklist_add.add_argument("name")
    blocklist_remove = blocklist_commands.add_parser(
        "remove",
        help="remove a blocked name",
    )
    blocklist_remove.add_argument("name")
    blocklist_import = blocklist_commands.add_parser(
        "import-json",
        help="seed the database from a legacy blocked_names JSON file",
    )
    blocklist_import.add_argument("path", type=Path)
    subparsers.add_parser("today", help="print today's measured context")
    day_parser = subparsers.add_parser("day", help="print context for a date")
    day_parser.add_argument("date")
    subparsers.add_parser("apps", help="summarize app usage")
    subparsers.add_parser("patterns", help="print deterministic activity patterns")
    context_parser = subparsers.add_parser("context", help="print captured context")
    context_parser.add_argument("--hours", type=float, default=2)
    subparsers.add_parser("compile", help="compile stored frames into episodes")
    search_parser = subparsers.add_parser(
        "search",
        help="search episode embeddings",
    )
    search_parser.add_argument("query")
    search_parser.add_argument("--top-k", type=_positive_int, default=10)
    search_parser.add_argument("--day", type=_parse_day)
    search_parser.add_argument("--app")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    args = build_parser().parse_args(argv)
    if args.command == "doctor":
        return doctor()
    if args.command == "mcp":
        from cortex.mcp_server import main as mcp_main

        mcp_main()
        return 0
    if args.command == "migrate":
        try:
            PostgresDatabase(get_settings().database_dsn).migrate()
            print("Database migrations applied")
            return 0
        except (psycopg.Error, OSError) as exc:
            logging.getLogger(__name__).error(
                "database migration failed",
                extra={"error": type(exc).__name__},
            )
            print(f"FAIL: database migration unavailable: {type(exc).__name__}")
            return 1
    if args.command == "seed":
        from cortex.db.ingest import IngestWriter
        from cortex.db.synthetic import generate_synthetic_frames

        try:
            writer = IngestWriter(PostgresDatabase(get_settings().database_dsn))
            count = 0
            for frame in generate_synthetic_frames(args.count):
                writer.write_frame(frame)
                count += 1
            print(f"Seeded {count} synthetic frames")
            return 0
        except (psycopg.Error, OSError, ValueError) as exc:
            logging.getLogger(__name__).error(
                "synthetic seed failed",
                extra={"error": type(exc).__name__},
            )
            print(f"FAIL: database seed unavailable: {type(exc).__name__}")
            return 1
    if args.command == "consent":
        from cortex.privacy.consent import ConsentStore

        consent = ConsentStore(Path.home() / ".cortexmcp" / "consent.json")
        consent.grant()
        print("Capture consent granted.")
        return 0
    if args.command == "blocklist":
        from cortex.privacy.blocklist import Blocklist

        try:
            blocklist = Blocklist(PostgresDatabase(get_settings().database_dsn))
            if args.blocklist_command == "list":
                names = blocklist.names()
                if names:
                    for name in names:
                        print(name)
                else:
                    print("Blocklist is empty.")
                return 0
            if args.blocklist_command == "add":
                name = blocklist.add(args.name)
                print(f"Added blocklist name: {name}")
                return 0
            if args.blocklist_command == "remove":
                removed = blocklist.remove(args.name)
                print(
                    f"Removed blocklist name: {args.name}"
                    if removed
                    else "Blocklist name not found."
                )
                return 0
            imported = blocklist.import_json(args.path)
            print(f"Imported {imported} names into the database blocklist.")
            return 0
        except (psycopg.Error, OSError, TypeError, ValueError) as exc:
            logging.getLogger(__name__).error(
                "blocklist operation failed",
                extra={"error": type(exc).__name__},
            )
            print(f"FAIL: blocklist unavailable: {type(exc).__name__}")
            return 1
    if args.command == "record":
        from cortex.capture.recording import RecorderProcess
        from cortex.privacy.consent import ConsentStore

        recorder = RecorderProcess(Path.home() / ".cortexmcp" / "recorder.pid")
        if args.status:
            pid = recorder.status()
            print(f"Recording pid: {pid}" if pid else "Recorder stopped")
            return 0
        if args.stop:
            stopped = recorder.stop()
            print("Recorder stopped" if stopped else "Recorder was not running")
            return 0
        consent = ConsentStore(Path.home() / ".cortexmcp" / "consent.json")
        if not consent.is_granted():
            print("FAIL: capture consent is not granted; run `cortex consent` first")
            return 1
        pid = recorder.start()
        print(f"Recorder started with pid {pid}")
        return 0
    if args.command == "compile":
        from cortex.compile.runner import compile_database_frames
        from cortex.compile.tier2 import create_tier2_labeler
        from cortex.db.episodes import EpisodeWriter

        try:
            settings = get_settings()
            reader = PostgresDatabase(settings.database_readonly_dsn)
            writer = EpisodeWriter(PostgresDatabase(settings.database_dsn))
            frame_count, episode_count = compile_database_frames(
                reader,
                writer,
                tier2_labeler=create_tier2_labeler(settings),
            )
            print(
                f"Compiled {episode_count} episodes from {frame_count} frames"
            )
            return 0
        except (psycopg.Error, OSError, ValueError, RuntimeError, ImportError) as exc:
            logging.getLogger(__name__).error(
                "episode compilation failed",
                extra={"error": type(exc).__name__},
            )
            print(f"FAIL: episode compilation unavailable: {type(exc).__name__}")
            return 1
    if args.command in {"today", "day", "apps", "patterns"}:
        try:
            database = PostgresDatabase(get_settings().database_dsn)
            if args.command == "day":
                try:
                    day = datetime.strptime(args.date, "%Y-%m-%d").replace(tzinfo=UTC)
                except ValueError:
                    print("FAIL: date must use YYYY-MM-DD")
                    return 1
                start = day
                end = day + timedelta(days=1)
            else:
                start = datetime.now(UTC).replace(
                    hour=0, minute=0, second=0, microsecond=0
                )
                end = datetime.now(UTC)
            rows = database.rows(
                """
                SELECT app_name, window_title, url,
                       MIN(captured_at), MAX(captured_at),
                       SUM(key_count), SUM(click_count), SUM(scroll_count)
                FROM frames
                WHERE captured_at >= %s AND captured_at < %s
                GROUP BY app_name, window_title, url
                ORDER BY MIN(captured_at)
                """,
                (start, end),
            )
            if args.command == "apps":
                totals: dict[str, int] = {}
                for row in rows:
                    totals[row[0]] = totals.get(row[0], 0) + 1
                for app_name, scrolls in sorted(
                    totals.items(), key=lambda item: (-item[1], item[0])
                ):
                    print(f"{app_name}: {scrolls}")
            elif args.command == "patterns":
                for app_name in sorted({str(row[0]) for row in rows}):
                    print(app_name)
            else:
                for row in rows:
                    print(
                        f"{row[0]} | {row[1]} | {row[2] or '-'} "
                        f"| {row[3].isoformat()} -> {row[4].isoformat()} "
                        f"| keys={row[5]} clicks={row[6]} scrolls={row[7]}"
                    )
                if not rows:
                    print("No context frames found.")
            return 0
        except (psycopg.Error, OSError, ValueError) as exc:
            print(f"FAIL: database query unavailable: {type(exc).__name__}")
            return 1
    if args.command == "search":
        from cortex.compile.embeddings import (
            SentenceTransformerEmbedder,
        )
        from cortex.compile.search import rank_episode_rows

        try:
            settings = get_settings()
            database = PostgresDatabase(get_settings().database_readonly_dsn)
            stored_models = database.rows(
                "SELECT DISTINCT embedding_model FROM episodes "
                "WHERE embedding IS NOT NULL"
            )
            mismatched_models = [
                row[0]
                for row in stored_models
                if row[0] != settings.embedding_model
            ]
            if mismatched_models:
                labels = ", ".join(
                    sorted(
                        {
                            str(model) if model is not None else "unknown model"
                            for model in mismatched_models
                        }
                    )
                )
                print(
                    "WARNING: skipping episode vectors from "
                    f"{labels}; configured model is {settings.embedding_model}. "
                    "Recompile episodes to refresh them.",
                    file=sys.stderr,
                )

            conditions = [
                "embedding IS NOT NULL",
                "embedding_model = %s",
            ]
            params: list[object] = [settings.embedding_model]
            if args.day is not None:
                day_start = datetime.combine(args.day, time.min, tzinfo=UTC)
                conditions.append("started_at >= %s AND started_at < %s")
                params.extend((day_start, day_start + timedelta(days=1)))
            if args.app:
                conditions.append("position(lower(%s) in lower(app_name)) > 0")
                params.append(args.app)

            rows = database.rows(
                """
                SELECT app_name, started_at, ended_at, summary_text, embedding::text
                FROM episodes
                WHERE
                """
                + " AND ".join(conditions),
                tuple(params),
            )
            if not rows:
                print("No compatible episode embeddings found.")
                return 0

            query_embedding = SentenceTransformerEmbedder(
                settings.embedding_model
            ).embed(args.query)
            hits = rank_episode_rows(rows, query_embedding, args.top_k)
            for hit in hits:
                print(
                    f"{hit.score:.4f} | {hit.app_name} | "
                    f"{hit.started_at.isoformat()} -> {hit.ended_at.isoformat()} | "
                    f"{hit.summary_text}"
                )
            return 0
        except (
            psycopg.Error,
            OSError,
            ValueError,
            RuntimeError,
            ImportError,
        ) as exc:
            print(f"FAIL: episode search unavailable: {type(exc).__name__}")
            return 1
    if args.command == "context":
        try:
            database = PostgresDatabase(get_settings().database_readonly_dsn)
            rows = database.rows(
                """
                SELECT app_name, window_title, url,
                       MIN(captured_at), MAX(captured_at),
                       SUM(key_count), SUM(click_count), SUM(scroll_count)
                FROM frames
                WHERE captured_at >= NOW() - (%s * INTERVAL '1 hour')
                GROUP BY app_name, window_title, url
                ORDER BY MIN(captured_at)
                """,
                (args.hours,),
            )
            for row in rows:
                print(
                    f"{row[0]} | {row[1]} | {row[2] or '-'} "
                    f"| {row[3].isoformat()} -> {row[4].isoformat()} "
                    f"| keys={row[5]} clicks={row[6]} scrolls={row[7]}"
                )
            if not rows:
                print("No context frames found.")
            return 0
        except (psycopg.Error, OSError, ValueError) as exc:
            logging.getLogger(__name__).error(
                "context query failed",
                extra={"error": type(exc).__name__},
            )
            print(f"FAIL: database context unavailable: {type(exc).__name__}")
            return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
