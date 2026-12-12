import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from cortex.config import get_settings
from cortex.db.dashboard import (
    admin_stats,
    episode_extracted_text,
    list_user_sessions,
    list_users,
    session_summary,
)
from cortex.db.postgres import PostgresDatabase
from cortex.pipeline_controller import (
    PipelineConflictError,
    PipelineController,
    PipelineControllerError,
)

logger = logging.getLogger(__name__)


class PipelineStartRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    database = PostgresDatabase(settings.database_dsn)
    controller = PipelineController(
        database,
        database_readonly_dsn=settings.database_readonly_dsn,
    )
    app.state.database = database
    app.state.controller = controller
    app.state.schema_ready = False
    try:
        database.migrate()
        app.state.schema_ready = True
    except (OSError, psycopg.Error, RuntimeError) as exc:
        logger.error(
            "dashboard database startup failed",
            extra={"error": type(exc).__name__},
        )
    try:
        yield
    finally:
        await asyncio.to_thread(controller.shutdown)


app = FastAPI(
    title="CortexMCP Dashboard API",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(Exception)
async def unexpected_error_handler(
    _request: Request,
    exc: Exception,
) -> JSONResponse:
    logger.error(
        "unhandled dashboard API error",
        extra={"error": type(exc).__name__},
    )
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error"},
    )


def _database(request: Request) -> PostgresDatabase:
    if not request.app.state.schema_ready:
        raise HTTPException(
            status_code=503,
            detail="Database is unavailable",
        )
    return request.app.state.database


def _ensure_user(database: PostgresDatabase, user_id: str) -> None:
    if not database.rows("SELECT id FROM users WHERE id = %s", (user_id,)):
        raise HTTPException(status_code=404, detail="User not found")


@app.get("/health", response_model=None)
def health(request: Request) -> JSONResponse | dict[str, str]:
    try:
        request.app.state.database.scalar("SELECT 1")
        if not request.app.state.schema_ready:
            return JSONResponse(
                status_code=503,
                content={"status": "degraded", "database": "schema unavailable"},
            )
        return {"status": "ok", "database": "connected"}
    except (OSError, psycopg.Error):
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unavailable"},
        )


@app.get("/pipeline/status")
def pipeline_status(request: Request) -> dict[str, Any]:
    _database(request)
    try:
        return request.app.state.controller.status()
    except (OSError, psycopg.Error, RuntimeError) as exc:
        logger.error(
            "could not read pipeline status",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(
            status_code=503,
            detail="Pipeline status is unavailable",
        ) from exc


@app.post("/pipeline/start")
def start_pipeline(
    payload: PipelineStartRequest,
    request: Request,
) -> dict[str, str]:
    _database(request)
    try:
        return request.app.state.controller.start(payload.user_id)
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PipelineConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (OSError, psycopg.Error, RuntimeError) as exc:
        logger.error(
            "could not start capture pipeline",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(
            status_code=503,
            detail="Could not start the capture pipeline",
        ) from exc


@app.post("/pipeline/stop")
def stop_pipeline(request: Request) -> dict[str, Any]:
    _database(request)
    try:
        return request.app.state.controller.stop()
    except PipelineConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except PipelineControllerError as exc:
        logger.error(
            "pipeline stopped with a processing error",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(
            status_code=500,
            detail="Pipeline stopped with a processing error",
        ) from exc
    except (OSError, psycopg.Error, RuntimeError, ValueError, ImportError) as exc:
        logger.error(
            "could not stop capture pipeline",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(
            status_code=500,
            detail="Pipeline stopped with a processing error",
        ) from exc


@app.get("/users")
def users(request: Request) -> list[dict[str, str]]:
    try:
        return list_users(_database(request))
    except HTTPException:
        raise
    except (OSError, psycopg.Error) as exc:
        logger.error(
            "could not load dashboard users",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail="Users are unavailable") from exc


@app.get("/users/{user_id}/sessions")
def user_sessions(user_id: str, request: Request) -> list[dict[str, Any]]:
    try:
        database = _database(request)
        _ensure_user(database, user_id)
        return list_user_sessions(database, user_id)
    except HTTPException:
        raise
    except (OSError, psycopg.Error) as exc:
        logger.error(
            "could not load user sessions",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(
            status_code=503,
            detail="User sessions are unavailable",
        ) from exc


@app.get("/users/{user_id}/session/{session_id}/summary")
def user_session_summary(
    user_id: str,
    session_id: UUID,
    request: Request,
) -> dict[str, Any]:
    try:
        database = _database(request)
        _ensure_user(database, user_id)
        summary = session_summary(database, user_id, session_id)
        if summary is None:
            raise HTTPException(status_code=404, detail="Session not found")
        return summary
    except HTTPException:
        raise
    except (OSError, psycopg.Error, ValueError) as exc:
        logger.error(
            "could not load session summary",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(
            status_code=503,
            detail="Session summary is unavailable",
        ) from exc


@app.get("/users/{user_id}/session/{session_id}/episode/{episode_id}/text")
def user_episode_extracted_text(
    user_id: str,
    session_id: UUID,
    episode_id: int,
    request: Request,
) -> list[dict[str, Any]]:
    try:
        database = _database(request)
        _ensure_user(database, user_id)
        segments = episode_extracted_text(
            database,
            user_id,
            session_id,
            episode_id,
        )
        if segments is None:
            raise HTTPException(status_code=404, detail="Episode not found")
        return segments
    except HTTPException:
        raise
    except (OSError, psycopg.Error, ValueError) as exc:
        logger.error(
            "could not load episode extracted text",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(
            status_code=503,
            detail="Episode text is unavailable",
        ) from exc


@app.get("/admin/stats")
def dashboard_admin_stats(request: Request) -> dict[str, Any]:
    try:
        return admin_stats(_database(request))
    except HTTPException:
        raise
    except (OSError, psycopg.Error, ValueError) as exc:
        logger.error(
            "could not load admin statistics",
            extra={"error": type(exc).__name__},
        )
        raise HTTPException(
            status_code=503,
            detail="Admin statistics are unavailable",
        ) from exc
