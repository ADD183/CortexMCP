from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from cortex.compile.embeddings import cosine_similarity


@dataclass(frozen=True)
class SearchHit:
    score: float
    app_name: str
    started_at: datetime
    ended_at: datetime
    summary_text: str


def _parse_vector(value: object) -> list[float]:
    text = str(value).strip()
    if not (text.startswith("[") and text.endswith("]")):
        raise ValueError("stored episode embedding is not a pgvector value")
    return [float(item) for item in text[1:-1].split(",") if item]


def rank_episode_rows(
    rows: Sequence[tuple[object, ...]],
    query_embedding: list[float],
    top_k: int,
) -> list[SearchHit]:
    if top_k < 1:
        raise ValueError("top_k must be positive")

    hits: list[SearchHit] = []
    for app_name, started_at, ended_at, summary_text, stored_embedding in rows:
        vector = _parse_vector(stored_embedding)
        score = cosine_similarity(query_embedding, vector)
        hits.append(
            SearchHit(
                score=score,
                app_name=str(app_name),
                started_at=started_at,
                ended_at=ended_at,
                summary_text=str(summary_text),
            )
        )
    hits.sort(
        key=lambda hit: (
            -hit.score,
            hit.started_at,
            hit.app_name.casefold(),
            hit.summary_text,
        )
    )
    return hits[:top_k]
