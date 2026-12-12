from hashlib import sha256
from json import dumps
from typing import Protocol
from uuid import UUID

from psycopg.types.json import Jsonb

from cortex.models import FramePayload


class FrameDatabase(Protocol):
    def execute(self, query: str, params: tuple[object, ...] = ()) -> object:
        """Execute a write and return its database identifier."""


class IngestWriter:
    """Writes only the structured, already-redacted frame supplied to it."""

    def __init__(
        self,
        database: FrameDatabase,
        user_id: str | None = None,
        session_id: UUID | None = None,
    ) -> None:
        self.database = database
        self.user_id = user_id
        self.session_id = session_id

    def write_frame(self, frame: FramePayload) -> int:
        idempotency_key = sha256(
            dumps(
                {
                    "captured_at": frame.captured_at.isoformat(),
                    "app_name": frame.app_name,
                    "window_title": frame.window_title,
                    "url": frame.url,
                    "device_name": frame.device_name,
                    "text": frame.text,
                    "extraction_method": frame.extraction_method,
                    "ocr_confidence": frame.ocr_confidence,
                    "user_id": self.user_id or frame.user_id,
                    "session_id": str(self.session_id or frame.session_id or ""),
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        frame_id = self.database.execute(
            """
            INSERT INTO frames (
                idempotency_key,
                captured_at,
                app_name,
                window_title,
                url,
                device_name,
                redacted_text,
                key_count,
                click_count,
                scroll_count,
                extraction_method,
                ocr_confidence,
                perceptual_hash,
                inferred,
                user_id,
                session_id,
                redactions_applied,
                is_seeded
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, FALSE
            )
            ON CONFLICT (idempotency_key) DO UPDATE
            SET captured_at = EXCLUDED.captured_at
            RETURNING id
            """,
            (
                idempotency_key,
                frame.captured_at,
                frame.app_name,
                frame.window_title,
                frame.url,
                frame.device_name,
                frame.text,
                frame.input_counts.keys,
                frame.input_counts.clicks,
                frame.input_counts.scrolls,
                frame.extraction_method,
                frame.ocr_confidence,
                frame.perceptual_hash,
                Jsonb(frame.inferred),
                self.user_id or frame.user_id,
                self.session_id or frame.session_id,
                frame.redactions_applied,
            ),
        )
        return int(frame_id)

    def write_batch(self, frames: list[FramePayload]) -> list[int]:
        ids: list[int] = []
        for frame in frames:
            ids.append(self.write_frame(frame))
        return ids
