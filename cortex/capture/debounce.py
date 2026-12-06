from dataclasses import dataclass
from time import monotonic


@dataclass
class CaptureDebouncer:
    minimum_seconds: float
    _last_capture_at: float | None = None

    def should_capture(self) -> bool:
        now = monotonic()
        if (
            self._last_capture_at is not None
            and now - self._last_capture_at < self.minimum_seconds
        ):
            return False
        self._last_capture_at = now
        return True
