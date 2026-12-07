from typing import Protocol

from cortex.compile.episodes import compile_episodes
from cortex.db.episodes import EpisodeWriter
from cortex.models import FramePayload, InputCounts


class FrameReader(Protocol):
    def rows(
        self,
        query: str,
        params: tuple[object, ...] = (),
    ) -> list[tuple[object, ...]]:
        """Read source frames for deterministic compilation."""


def load_frames(database: FrameReader) -> list[FramePayload]:
    rows = database.rows(
        """
        SELECT id, captured_at, app_name, window_title, url, device_name,
               redacted_text, key_count, click_count, scroll_count
        FROM frames
        ORDER BY captured_at, id
        """
    )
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
        )
        for row in rows
    ]


def compile_database_frames(
    reader: FrameReader,
    writer: EpisodeWriter,
) -> tuple[int, int]:
    frames = load_frames(reader)
    episodes = compile_episodes(frames)
    for episode in episodes:
        writer.write_episode(episode)
    return len(frames), len(episodes)
