import logging
from collections import deque
from collections.abc import Sequence
from datetime import UTC, datetime
from re import Pattern
from threading import Lock

import psycopg
from PIL import Image

from cortex.capture.deduplication import PerceptualDedupe
from cortex.capture.window import ActiveWindow
from cortex.models import Extractor, FramePayload, InputCounts, Sink
from cortex.privacy.delete import release_image
from cortex.privacy.exclusions import ExclusionEngine
from cortex.privacy.redaction import redact_sensitive_text
from cortex.privacy.redaction_log import RedactionLogger

logger = logging.getLogger(__name__)


class CaptureJob:
    def __init__(self, window: ActiveWindow, image: Image.Image) -> None:
        self.window = window
        self.image = image


class BoundedCaptureQueue:
    def __init__(self, maxsize: int = 8) -> None:
        self.maxsize = maxsize
        self._items: deque[CaptureJob] = deque()
        self._lock = Lock()

    def put(self, item: CaptureJob) -> bool:
        with self._lock:
            if len(self._items) >= self.maxsize:
                return False
            self._items.append(item)
            return True

    def get(self) -> CaptureJob | None:
        with self._lock:
            return self._items.popleft() if self._items else None


class CapturePipeline:
    def __init__(
        self,
        extractor: Extractor,
        sink: Sink,
        exclusions: ExclusionEngine,
        queue: BoundedCaptureQueue | None = None,
        redaction_logger: RedactionLogger | None = None,
    ) -> None:
        self.extractor = extractor
        self.sink = sink
        self.exclusions = exclusions
        self.queue = queue or BoundedCaptureQueue()
        self.redaction_logger = redaction_logger
        self.dedupe = PerceptualDedupe()

    def process(
        self,
        window: ActiveWindow,
        image: Image.Image,
        input_counts: InputCounts | None = None,
        blocklist_patterns: Sequence[Pattern[str]] = (),
    ) -> int | None:
        exclusion = self.exclusions.check(
            window.process_name,
            window.url,
            window.title,
            tuple(blocklist_patterns),
        )
        if exclusion.blocked:
            release_image(image)
            return None
        if self.dedupe.is_duplicate(image):
            release_image(image)
            return None

        image_released = False
        try:
            try:
                extraction = self.extractor.extract(image)
            finally:
                release_image(image)
                image_released = True
            redacted = redact_sensitive_text(extraction.text, blocklist_patterns)
            redacted_title = redact_sensitive_text(
                window.title,
                blocklist_patterns,
            )
            combined_counts = dict(redacted.rule_counts)
            for rule_name, count in redacted_title.rule_counts.items():
                combined_counts[rule_name] = (
                    combined_counts.get(rule_name, 0) + count
                )
            if self.redaction_logger:
                self.redaction_logger.log_counts(combined_counts)
            frame = FramePayload(
                captured_at=datetime.now(UTC),
                app_name=window.app_name,
                window_title=redacted_title.text,
                url=window.url,
                device_name=window.device_name,
                text=redacted.text,
                input_counts=input_counts or InputCounts(),
                extraction_method=extraction.method,
                ocr_confidence=(
                    extraction.confidence if extraction.method == "ocr" else None
                ),
                redactions_applied=sum(combined_counts.values()),
            )
            return self.sink.write_frame(frame)
        except (OSError, RuntimeError, ValueError, psycopg.Error) as exc:
            logger.warning(
                "capture processing failed",
                extra={"error": type(exc).__name__},
            )
            return None
        finally:
            if not image_released:
                release_image(image)
