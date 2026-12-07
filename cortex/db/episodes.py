from typing import Protocol

from psycopg.types.json import Jsonb

from cortex.compile.embeddings import DeterministicEmbedder, Embedder
from cortex.models import Episode


class EpisodeDatabase(Protocol):
    def execute(self, query: str, params: tuple[object, ...] = ()) -> object:
        """Execute an episode insert."""


class EpisodeWriter:
    def __init__(
        self,
        database: EpisodeDatabase,
        embedder: Embedder | None = None,
    ) -> None:
        self.database = database
        self.embedder = embedder or DeterministicEmbedder()

    def write_episode(self, episode: Episode) -> int:
        embedding = self.embedder.embed(
            f"{episode.app_name} {episode.window_title} {episode.summary}"
        )
        episode_id = self.database.execute(
            """
            INSERT INTO episodes (
                started_at,
                ended_at,
                app_name,
                window_title,
                summary,
                frame_ids,
                inferred,
                embedding
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector)
            RETURNING id
            """,
            (
                episode.started_at,
                episode.ended_at,
                episode.app_name,
                episode.window_title,
                episode.summary,
                list(episode.frame_ids),
                Jsonb(episode.inferred),
                "[" + ",".join(str(value) for value in embedding) + "]",
            ),
        )
        return int(episode_id)
