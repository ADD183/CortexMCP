from contextlib import closing
from pathlib import Path
from typing import Any

import psycopg


class PostgresDatabase:
    """Small PostgreSQL adapter used by ingest and compiler stages."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def connect(self) -> psycopg.Connection[Any]:
        return psycopg.connect(self.dsn)

    def table_exists(self, table_name: str) -> bool:
        with (
            closing(self.connect()) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_schema = 'public' AND table_name = %s
                )
                """,
                (table_name,),
            )
            return bool(cursor.fetchone()[0])

    def scalar(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        with (
            closing(self.connect()) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(query, params)
            row = cursor.fetchone()
            return row[0] if row else None

    def rows(self, query: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
        with (
            closing(self.connect()) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(query, params)
            return cursor.fetchall()

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        with (
            closing(self.connect()) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(query, params)
            row = cursor.fetchone() if cursor.description is not None else None
            connection.commit()
            return row[0] if row else None

    def close(self) -> None:
        return None

    def migrate(self) -> None:
        migration_dir = Path(__file__).resolve().parent / "migrations"
        for migration in sorted(migration_dir.glob("*.sql")):
            with (
                closing(self.connect()) as connection,
                connection.cursor() as cursor,
            ):
                cursor.execute(migration.read_text(encoding="utf-8"))
                connection.commit()
