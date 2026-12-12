import logging
import os
import signal
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import RLock
from typing import Any, Protocol
from uuid import UUID, uuid4

from cortex.capture.recording import RecorderProcess
from cortex.compile.episodes import compile_episodes
from cortex.compile.runner import load_frames
from cortex.db.dashboard import live_episode_count
from cortex.db.episodes import EpisodeWriter
from cortex.db.postgres import PostgresDatabase
from cortex.privacy.consent import ConsentStore

logger = logging.getLogger(__name__)


class ControllerDatabase(Protocol):
    def rows(
        self,
        query: str,
        params: tuple[object, ...] = (),
    ) -> list[tuple[Any, ...]]:
        """Read a controller record."""

    def execute(
        self,
        query: str,
        params: tuple[object, ...] = (),
    ) -> Any:
        """Write a controller record."""


class PipelineControllerError(RuntimeError):
    pass


class PipelineConflictError(PipelineControllerError):
    pass


@dataclass
class ActiveRun:
    user_id: str
    session_id: UUID
    started_at: datetime
    process: subprocess.Popen[bytes]


class PipelineController:
    def __init__(
        self,
        database: ControllerDatabase,
        database_readonly_dsn: str,
        consent_store: ConsentStore | None = None,
        stop_timeout_seconds: float = 12.0,
    ) -> None:
        self.database = database
        self.database_readonly_dsn = database_readonly_dsn
        self.consent_store = consent_store or ConsentStore(
            Path.home() / ".cortexmcp" / "consent.json"
        )
        self.stop_timeout_seconds = stop_timeout_seconds
        self._lock = RLock()
        self._active: ActiveRun | None = None
        self._last_run: dict[str, Any] | None = None

    def start(self, user_id: str) -> dict[str, Any]:
        with self._lock:
            self._reap_exited_run()
            if self._active is not None:
                raise PipelineConflictError("A capture session is already running")
            if not self.consent_store.is_granted():
                raise PermissionError("Capture consent is required before starting")
            if not self.database.rows(
                "SELECT id FROM users WHERE id = %s",
                (user_id,),
            ):
                raise ValueError("Unknown user")
            if RecorderProcess(
                Path.home() / ".cortexmcp" / "recorder.pid"
            ).status():
                raise PipelineConflictError(
                    "The CLI recorder is already running; stop it before using the dashboard"
                )

            session_id = uuid4()
            started_at = datetime.now(UTC)
            self.database.execute(
                """
                INSERT INTO pipeline_sessions (
                    id, user_id, started_at, status, episode_count
                )
                VALUES (%s, %s, %s, 'starting', 0)
                """,
                (session_id, user_id, started_at),
            )

            environment = os.environ.copy()
            environment["CORTEX_ACTIVE_USER_ID"] = user_id
            environment["CORTEX_ACTIVE_SESSION_ID"] = str(session_id)
            repo_root = Path(__file__).resolve().parents[1]
            creationflags = (
                subprocess.CREATE_NEW_PROCESS_GROUP
                if sys.platform == "win32"
                else 0
            )
            try:
                process = subprocess.Popen(
                    [sys.executable, "-m", "cortex.capture.worker"],
                    cwd=repo_root,
                    env=environment,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creationflags,
                )
            except OSError as exc:
                self._update_session(session_id, "failed", datetime.now(UTC), 0)
                raise PipelineControllerError(
                    "Could not launch the capture worker"
                ) from exc

            try:
                self.database.execute(
                    """
                    UPDATE pipeline_sessions
                    SET status = 'running', process_id = %s
                    WHERE id = %s
                    """,
                    (process.pid, session_id),
                )
            except Exception:
                self._stop_process(process)
                self._update_session(
                    session_id,
                    "failed",
                    datetime.now(UTC),
                    0,
                )
                raise
            self._active = ActiveRun(user_id, session_id, started_at, process)
            self._last_run = {
                "user_id": user_id,
                "session_id": str(session_id),
                "started_at": started_at,
                "live_episode_count": 0,
            }
            return {"session_id": str(session_id), "status": "running"}

    def stop(self) -> dict[str, Any]:
        with self._lock:
            self._reap_exited_run()
            run = self._active
            if run is None:
                raise PipelineConflictError(
                    "No dashboard capture session is running"
                )

            try:
                self._stop_process(run.process)
                frames = load_frames(
                    PostgresDatabase(self.database_readonly_dsn),
                    run.session_id,
                )
                episodes = compile_episodes(frames)
                if episodes:
                    writer = EpisodeWriter(self.database)
                    for episode in episodes:
                        writer.write_episode(episode)
                episode_count = int(
                    self.database.rows(
                        """
                        SELECT COUNT(*)
                        FROM episodes
                        WHERE user_id = %s AND session_id = %s AND status = 'stored'
                        """,
                        (run.user_id, run.session_id),
                    )[0][0]
                )
                stopped_at = datetime.now(UTC)
                self._update_session(
                    run.session_id,
                    "stopped",
                    stopped_at,
                    episode_count,
                )
            except Exception as exc:
                logger.exception("Could not finish dashboard capture session")
                try:
                    self._update_session(
                        run.session_id,
                        "failed",
                        datetime.now(UTC),
                        0,
                    )
                except Exception:
                    logger.exception("Could not update failed dashboard session")
                self._active = None
                raise PipelineControllerError(
                    "Pipeline stopped, but session processing did not complete"
                ) from exc

            self._active = None
            self._last_run = {
                "user_id": run.user_id,
                "session_id": str(run.session_id),
                "started_at": run.started_at,
                "live_episode_count": episode_count,
            }
            return {
                "session_id": str(run.session_id),
                "status": "stopped",
                "episode_count": episode_count,
            }

    def status(self) -> dict[str, Any]:
        with self._lock:
            self._reap_exited_run()
            run = self._active
            if run is None:
                last = self._last_run or {}
                return {
                    "running": False,
                    "user_id": last.get("user_id"),
                    "session_id": last.get("session_id"),
                    "started_at": last.get("started_at"),
                    "live_episode_count": int(
                        last.get("live_episode_count", 0)
                    ),
                }
            return {
                "running": True,
                "user_id": run.user_id,
                "session_id": str(run.session_id),
                "started_at": run.started_at,
                "live_episode_count": live_episode_count(
                    self.database,
                    run.session_id,
                ),
            }

    def shutdown(self) -> None:
        with self._lock:
            if self._active is not None:
                try:
                    self.stop()
                except Exception:
                    logger.exception(
                        "Could not stop capture worker during API shutdown"
                    )

    def _reap_exited_run(self) -> None:
        run = self._active
        if run is None or run.process.poll() is None:
            return
        stopped_at = datetime.now(UTC)
        try:
            episode_count = int(
                self.database.rows(
                    """
                    SELECT COUNT(*)
                    FROM episodes
                    WHERE user_id = %s AND session_id = %s AND status = 'stored'
                    """,
                    (run.user_id, run.session_id),
                )[0][0]
            )
            status = "stopped" if run.process.returncode == 0 else "failed"
            self._update_session(run.session_id, status, stopped_at, episode_count)
            self._last_run = {
                "user_id": run.user_id,
                "session_id": str(run.session_id),
                "started_at": run.started_at,
                "live_episode_count": episode_count,
            }
        finally:
            self._active = None

    def _stop_process(self, process: subprocess.Popen[bytes]) -> None:
        if process.poll() is not None:
            return
        try:
            if sys.platform == "win32":
                process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                process.terminate()
        except (OSError, ProcessLookupError, ValueError):
            if process.poll() is None:
                process.terminate()

        try:
            process.wait(timeout=self.stop_timeout_seconds)
            return
        except subprocess.TimeoutExpired:
            process.terminate()

        try:
            process.wait(timeout=3)
            return
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=3)

    def _update_session(
        self,
        session_id: UUID,
        status: str,
        stopped_at: datetime,
        episode_count: int,
    ) -> None:
        self.database.execute(
            """
            UPDATE pipeline_sessions
            SET status = %s, stopped_at = %s, episode_count = %s
            WHERE id = %s
            """,
            (status, stopped_at, episode_count, session_id),
        )
