import sys
from datetime import UTC, datetime
from types import SimpleNamespace

from psycopg.types.json import Jsonb

from cortex.compile.embeddings import (
    DeterministicEmbedder,
    SentenceTransformerEmbedder,
    cosine_similarity,
)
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
            self.query = ""

        def execute(self, query: str, params: tuple[object, ...] = ()) -> object:
            self.query = query
            self.params = params
            return 7

    database = RecordingDatabase()
    embedder = DeterministicEmbedder()
    writer = EpisodeWriter(database, embedder)
    episode = episode_from_window(
        datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
        datetime(2026, 12, 4, 9, 5, tzinfo=UTC),
        "Code.exe",
        "main.py",
        10,
        14,
    )

    assert writer.write_episode(episode) == 7
    embedding = str(database.params[14])
    assert embedding.startswith("[")
    assert len(embedding.split(",")) == 384
    assert database.params[15] == embedder.model_name
    assert database.params[16]
    assert isinstance(database.params[13], Jsonb)
    assert "ON CONFLICT (compile_key) DO UPDATE" in database.query


def test_sentence_transformer_embedder_uses_model_and_checks_dimensions(
    monkeypatch,
) -> None:
    class FakeModel:
        def __init__(self, model_name: str, device: str) -> None:
            assert model_name == "sentence-transformers/all-MiniLM-L6-v2"
            assert device == "cpu"

        def encode(self, text: str, normalize_embeddings: bool) -> list[float]:
            assert text == "a search query"
            assert normalize_embeddings is True
            return [0.0] * 384

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=FakeModel),
    )
    embedder = SentenceTransformerEmbedder(
        "sentence-transformers/all-MiniLM-L6-v2"
    )

    assert len(embedder.embed("a search query")) == 384
