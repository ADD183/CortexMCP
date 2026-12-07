import subprocess
import sys
from pathlib import Path

import psutil


class RecorderProcess:
    def __init__(self, pid_file: Path) -> None:
        self.pid_file = pid_file

    def status(self) -> int | None:
        if not self.pid_file.exists():
            return None
        try:
            pid = int(self.pid_file.read_text(encoding="ascii").strip())
            process = psutil.Process(pid)
            if "cortex.capture.worker" not in process.cmdline():
                return None
            return pid
        except (OSError, ValueError, psutil.Error):
            return None

    def start(self) -> int:
        existing = self.status()
        if existing:
            return existing
        self.pid_file.parent.mkdir(parents=True, exist_ok=True)
        process = subprocess.Popen(
            [sys.executable, "-m", "cortex.capture.worker"],
            creationflags=(
                subprocess.CREATE_NEW_PROCESS_GROUP
                if sys.platform == "win32"
                else 0
            ),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.pid_file.write_text(str(process.pid), encoding="ascii")
        return process.pid

    def stop(self) -> bool:
        pid = self.status()
        if pid is None:
            self.pid_file.unlink(missing_ok=True)
            return False
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            import os

            os.kill(pid, 15)
        self.pid_file.unlink(missing_ok=True)
        return True
