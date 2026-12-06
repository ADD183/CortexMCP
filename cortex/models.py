from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass(frozen=True)
class InputCounts:
    keys: int = 0
    clicks: int = 0
    scrolls: int = 0


@dataclass(frozen=True)
class FramePayload:
    captured_at: datetime
    app_name: str
    window_title: str
    url: str | None
    device_name: str
    text: str
    input_counts: InputCounts
    perceptual_hash: str | None = None
    inferred: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExtractionResult:
    text: str
    method: str
    confidence: float | None = None


@dataclass(frozen=True)
class Episode:
    started_at: datetime
    ended_at: datetime
    app_name: str
    window_title: str
    summary: str
    frame_ids: tuple[int, ...]
    inferred: dict[str, Any] = field(default_factory=dict)


class Extractor(Protocol):
    def extract(self, image: object) -> ExtractionResult:
        """Extract text or a visual description without persisting the image."""


class Sink(Protocol):
    def write_frame(self, frame: FramePayload) -> int:
        """Write only a redacted FramePayload and return its database ID."""
