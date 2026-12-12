from cortex.db.postgres import PostgresDatabase


class FakeCursor:
    def __init__(self, row=None) -> None:
        self.description = ("id",) if row is not None else None
        self.row = row
        self.executed = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, query, params):
        self.executed = (query, params)

    def fetchone(self):
        if self.description is None:
            raise AssertionError("fetchone must not run for a command without rows")
        return self.row


class FakeConnection:
    def __init__(self, cursor) -> None:
        self._cursor = cursor
        self.committed = False
        self.closed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


def test_execute_commits_commands_without_returning_rows(monkeypatch) -> None:
    cursor = FakeCursor()
    connection = FakeConnection(cursor)
    database = PostgresDatabase("postgresql://test")
    monkeypatch.setattr(database, "connect", lambda: connection)

    result = database.execute("UPDATE pipeline_sessions SET status = %s", ("stopped",))

    assert result is None
    assert connection.committed is True
    assert connection.closed is True


def test_execute_returns_first_column_when_command_returns_rows(monkeypatch) -> None:
    cursor = FakeCursor(row=(42,))
    connection = FakeConnection(cursor)
    database = PostgresDatabase("postgresql://test")
    monkeypatch.setattr(database, "connect", lambda: connection)

    result = database.execute("INSERT INTO episodes VALUES (...) RETURNING id", ())

    assert result == 42
    assert connection.committed is True
