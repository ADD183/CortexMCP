from uuid import UUID

import pytest

from cortex import pipeline_controller
from cortex.pipeline_controller import PipelineConflictError, PipelineController


class ControllerDatabase:
    def __init__(self) -> None:
        self.executions = []

    def rows(self, query: str, params=()):
        if "SELECT id FROM users" in query:
            return [("aryan",)]
        if "COUNT(*)" in query:
            return [(0,)]
        return []

    def execute(self, query: str, params=()):
        self.executions.append((query, params))


class FakeProcess:
    pid = 4321

    def __init__(self) -> None:
        self.returncode = None

    def poll(self):
        return self.returncode

    def send_signal(self, _signal):
        self.returncode = 0

    def terminate(self):
        self.returncode = 0

    def wait(self, timeout=None):
        if self.returncode is None:
            self.returncode = 0
        return self.returncode

    def kill(self):
        self.returncode = -9


class GrantedConsent:
    def is_granted(self):
        return True


class NoCliRecorder:
    def __init__(self, _path):
        pass

    def status(self):
        return None


def test_controller_starts_one_session_and_stops_cleanly(monkeypatch) -> None:
    database = ControllerDatabase()
    process = FakeProcess()
    popen_calls = []

    def fake_popen(command, **kwargs):
        popen_calls.append((command, kwargs))
        return process

    monkeypatch.setattr(pipeline_controller.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(pipeline_controller, "RecorderProcess", NoCliRecorder)
    monkeypatch.setattr(
        pipeline_controller,
        "PostgresDatabase",
        lambda _dsn: database,
    )
    controller = PipelineController(
        database,
        "postgresql://test",
        consent_store=GrantedConsent(),
    )

    started = controller.start("aryan")

    assert started["status"] == "running"
    assert popen_calls[0][0][-2:] == ["-m", "cortex.capture.worker"]
    environment = popen_calls[0][1]["env"]
    assert environment["CORTEX_ACTIVE_USER_ID"] == "aryan"
    assert UUID(environment["CORTEX_ACTIVE_SESSION_ID"]) == UUID(started["session_id"])
    with pytest.raises(PipelineConflictError):
        controller.start("aryan")

    stopped = controller.stop()

    assert stopped == {
        "session_id": started["session_id"],
        "status": "stopped",
        "episode_count": 0,
    }
    assert controller.status()["running"] is False
    assert any("status = 'running'" in query for query, _ in database.executions)
    assert any("status = %s" in query for query, _ in database.executions)
    assert process.returncode == 0


def test_controller_stop_without_active_session_conflicts() -> None:
    controller = PipelineController(
        ControllerDatabase(),
        "postgresql://test",
        consent_store=GrantedConsent(),
    )

    with pytest.raises(PipelineConflictError):
        controller.stop()
