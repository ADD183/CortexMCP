from typing import Protocol
from uuid import UUID

from cortex.compile.episodes import compile_episodes
from cortex.compile.tier2 import Tier2Labeler, apply_tier2_labels
from cortex.db.episodes import EpisodeWriter
from cortex.models import FramePayload, InputCounts


class FrameReader(Protocol):
    def rows(
        self,
        query: str,
        params: tuple[object, ...] = (),
    ) -> list[tuple[object, ...]]:
        """Read source frames for deterministic compilation."""


def load_frames(
    database: FrameReader,
    session_id: UUID | None = None,
) -> list[FramePayload]:
    query = """
        SELECT id, captured_at, app_name, window_title, url, device_name,
               redacted_text, key_count, click_count, scroll_count,
               user_id, session_id, redactions_applied
        FROM frames
    """
    params: tuple[object, ...] = ()
    if session_id is not None:
        query += " WHERE session_id = %s"
        params = (session_id,)
    rows = database.rows(query + " ORDER BY captured_at, id", params)
    return [
        FramePayload(
            captured_at=row[1],
            app_name=str(row[2]),
            window_title=str(row[3]),
            url=str(row[4]) if row[4] is not None else None,
            device_name=str(row[5]),
            text=str(row[6]),
            input_counts=InputCounts(
                keys=int(row[7]),
                clicks=int(row[8]),
                scrolls=int(row[9]),
            ),
            frame_id=int(row[0]),
            user_id=str(row[10]) if row[10] is not None else None,
            session_id=row[11],
            redactions_applied=int(row[12]),
        )
        for row in rows
    ]


def compile_database_frames(
    reader: FrameReader,
    writer: EpisodeWriter,
    session_id: UUID | None = None,
    tier2_labeler: Tier2Labeler | None = None,
) -> tuple[int, int]:
    frames = load_frames(reader, session_id)
    episodes = compile_episodes(frames)
    if tier2_labeler is not None:
        episodes = apply_tier2_labels(episodes, frames, tier2_labeler)
    for episode in episodes:
        writer.write_episode(episode)
    return len(frames), len(episodes)
