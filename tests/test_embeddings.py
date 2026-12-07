from datetime import UTC, datetime

from psycopg.types.json import Jsonb

from cortex.compile.embeddings import DeterministicEmbedder, cosine_similarity
from cortex.compile.episodes import episode_from_window
from cortex.db.episodes import EpisodeWriter


def test_deterministic_embedder_has_384_dimensions() -> None:
    embedding = DeterministicEmbedder().embed("CortexMCP architecture")
    assert len(embedding) == 384
    assert cosine_similarity(embedding, embedding) > 0.99


def test_episode_evidence_uses_first_and_last_frame() -> None:
    started = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
    ended = datetime(2026, 12, 4, 9, 5, tzinfo=UTC)
    episode = episode_from_window(started, ended, "Code.exe", "main.py", 10, 14)
    assert episode.frame_ids == (10, 14)


def test_episode_writer_persists_384_dimension_embedding() -> None:
    class RecordingDatabase:
        def __init__(self) -> None:
            self.params: tuple[object, ...] = ()

        def execute(self, _query: str, params: tuple[object, ...] = ()) -> object:
            self.params = params
            return 7

    database = RecordingDatabase()
    writer = EpisodeWriter(database)
    episode = episode_from_window(
        datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
        datetime(2026, 12, 4, 9, 5, tzinfo=UTC),
        "Code.exe",
        "main.py",
        10,
        14,
    )

    assert writer.write_episode(episode) == 7
    embedding = str(database.params[-1])
    assert embedding.startswith("[")
    assert len(embedding.split(",")) == 384
    assert isinstance(database.params[-2], Jsonb)
