import hashlib
import json
from typing import Protocol

from psycopg.types.json import Jsonb

from cortex.compile._time import SCHEMA_VERSION
from cortex.compile.embeddings import Embedder, SentenceTransformerEmbedder
from cortex.config import get_settings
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
        self.embedder = embedder or SentenceTransformerEmbedder(
            get_settings().embedding_model
        )

    def write_episode(self, episode: Episode) -> int:
        embedding = self.embedder.embed(episode.summary_text)
        if len(embedding) != 384:
            raise ValueError("episode embeddings must have 384 dimensions")
        compile_key = hashlib.sha256(
            json.dumps(
                {
                    "frame_ids": episode.frame_ids,
                    "schema_version": SCHEMA_VERSION,
                },
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()
        episode_id = self.database.execute(
            """
            INSERT INTO episodes (
                started_at,
                ended_at,
                app_name,
                window_title,
                summary,
                summary_text,
                site,
                page_labels,
                top_window_titles,
                duration_seconds,
                frame_ids,
                evidence_from,
                evidence_to,
                inferred,
                embedding,
                embedding_model,
                compile_key,
                user_id,
                session_id,
                redactions_applied
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s::vector, %s, %s, %s, %s, %s
            )
            ON CONFLICT (compile_key) DO UPDATE
            SET started_at = EXCLUDED.started_at,
                ended_at = EXCLUDED.ended_at,
                app_name = EXCLUDED.app_name,
                window_title = EXCLUDED.window_title,
                summary = EXCLUDED.summary,
                summary_text = EXCLUDED.summary_text,
                site = EXCLUDED.site,
                page_labels = EXCLUDED.page_labels,
                top_window_titles = EXCLUDED.top_window_titles,
                duration_seconds = EXCLUDED.duration_seconds,
                frame_ids = EXCLUDED.frame_ids,
                evidence_from = EXCLUDED.evidence_from,
                evidence_to = EXCLUDED.evidence_to,
                inferred = EXCLUDED.inferred,
                embedding = EXCLUDED.embedding,
                embedding_model = EXCLUDED.embedding_model,
                user_id = EXCLUDED.user_id,
                session_id = EXCLUDED.session_id,
                redactions_applied = EXCLUDED.redactions_applied
            RETURNING id
            """,
            (
                episode.started_at,
                episode.ended_at,
                episode.app_name,
                episode.window_title,
                episode.summary_text,
                episode.summary_text,
                episode.site,
                list(episode.page_labels),
                list(episode.top_window_titles),
                episode.duration_seconds,
                list(episode.frame_ids),
                episode.evidence_from,
                episode.evidence_to,
                Jsonb(episode.inferred),
                "[" + ",".join(str(value) for value in embedding) + "]",
                self.embedder.model_name,
                compile_key,
                episode.user_id,
                episode.session_id,
                episode.redactions_applied,
            ),
        )
        return int(episode_id)
