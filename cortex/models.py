from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID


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
    frame_id: int | None = None
    extraction_method: str = "unknown"
    ocr_confidence: float | None = None
    redactions_applied: int = 0
    user_id: str | None = None
    session_id: UUID | None = None


@dataclass(frozen=True)
class ExtractionResult:
    text: str
    method: str
    confidence: float | None = None
    low_confidence_word_ratio: float | None = None
    text_density: float | None = None


@dataclass(frozen=True)
class Episode:
    started_at: datetime
    ended_at: datetime
    app_name: str
    window_title: str
    summary_text: str
    frame_ids: tuple[int, ...]
    evidence_from: int
    evidence_to: int
    site: str | None = None
    page_labels: tuple[str, ...] = ()
    top_window_titles: tuple[str, ...] = ()
    duration_seconds: int = 0
    inferred: dict[str, Any] = field(default_factory=dict)
    user_id: str | None = None
    session_id: UUID | None = None
    redactions_applied: int = 0

    @property
    def summary(self) -> str:
        return self.summary_text


class Extractor(Protocol):
    def extract(self, image: object) -> ExtractionResult:
        """Extract text or a visual description without persisting the image."""


class Sink(Protocol):
    def write_frame(self, frame: FramePayload) -> int:
        """Write only a redacted FramePayload and return its database ID."""
