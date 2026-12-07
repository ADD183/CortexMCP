import psutil

from cortex.capture.recording import RecorderProcess


def test_status_recognizes_the_capture_worker(monkeypatch, tmp_path) -> None:
    pid_file = tmp_path / "recorder.pid"
    pid_file.write_text("1234", encoding="ascii")

    class FakeProcess:
        def __init__(self, pid: int) -> None:
            assert pid == 1234

        def cmdline(self) -> list[str]:
            return ["python.exe", "-m", "cortex.capture.worker"]

    monkeypatch.setattr(psutil, "Process", FakeProcess)

    assert RecorderProcess(pid_file).status() == 1234


def test_status_rejects_pid_reused_by_another_process(monkeypatch, tmp_path) -> None:
    pid_file = tmp_path / "recorder.pid"
    pid_file.write_text("1234", encoding="ascii")

    class FakeProcess:
        def __init__(self, _pid: int) -> None:
            pass

        def cmdline(self) -> list[str]:
            return ["python.exe", "unrelated.py"]

    monkeypatch.setattr(psutil, "Process", FakeProcess)

    assert RecorderProcess(pid_file).status() is None
