import hashlib
import math
from typing import Any, Protocol


class Embedder(Protocol):
    model_name: str

    def embed(self, text: str) -> list[float]:
        """Return a 384-dimensional local embedding."""


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model: Any | None = None

    def embed(self, text: str) -> list[float]:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise RuntimeError(
                    "sentence-transformers is required for episode embeddings"
                ) from exc
            self._model = SentenceTransformer(self.model_name, device="cpu")

        vector = self._model.encode(text, normalize_embeddings=True)
        embedding = [float(value) for value in vector]
        if len(embedding) != 384:
            raise ValueError(
                f"{self.model_name} returned {len(embedding)} dimensions; expected 384"
            )
        if not all(math.isfinite(value) for value in embedding):
            raise ValueError("embedding contains a non-finite value")
        return embedding


class DeterministicEmbedder:
    """Offline test fallback; its vectors do not encode semantic meaning."""

    model_name = "test-only/deterministic-sha256-384"

    def embed(self, text: str) -> list[float]:
        values: list[float] = []
        for index in range(384):
            digest = hashlib.sha256(f"{index}:{text}".encode()).digest()
            values.append(((digest[0] / 255.0) * 2.0) - 1.0)
        return values


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = sum(value * value for value in left) ** 0.5
    right_norm = sum(value * value for value in right) ** 0.5
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (left_norm * right_norm)
