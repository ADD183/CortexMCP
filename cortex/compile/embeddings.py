import hashlib
import json
from typing import Protocol
from urllib.request import Request, urlopen


class Embedder(Protocol):
    def embed(self, text: str) -> list[float]:
        """Return a 384-dimensional local embedding."""


class OllamaEmbedder:
    def __init__(self, base_url: str, model: str = "nomic-embed-text") -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    def embed(self, text: str) -> list[float]:
        payload = json.dumps({"model": self.model, "prompt": text}).encode("utf-8")
        request = Request(
            f"{self.base_url}/api/embeddings",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=20) as response:
            document = json.loads(response.read().decode("utf-8"))
            embedding = document["embedding"]
            if len(embedding) != 384:
                raise ValueError("Ollama embedding dimension was not 384")
            return [float(value) for value in embedding]


class DeterministicEmbedder:
    """Offline fallback used by tests; not a semantic embedding."""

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
