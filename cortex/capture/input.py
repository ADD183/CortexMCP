import time
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class InputSnapshot:
    keys: int
    clicks: int
    scrolls: int


class InputCounter:
    """Counts input events without retaining key names, text, or coordinates."""

    def __init__(
        self,
        key_pause_seconds: float = 1.5,
        on_key_pause: Callable[[], None] | None = None,
    ) -> None:
        self.key_pause_seconds = key_pause_seconds
        self.on_key_pause = on_key_pause
        self._keys = 0
        self._clicks = 0
        self._scrolls = 0
        self._last_key_at: float | None = None
        self._lock = Lock()
        self._listeners = []

    def record_key(self) -> None:
        now = time.monotonic()
        with self._lock:
            paused = (
                self._last_key_at is not None
                and now - self._last_key_at >= self.key_pause_seconds
            )
            self._keys += 1
            self._last_key_at = now
        if paused and self.on_key_pause:
            self.on_key_pause()

    def record_click(self) -> None:
        with self._lock:
            self._clicks += 1

    def record_scroll(self) -> None:
        with self._lock:
            self._scrolls += 1

    def snapshot_and_reset(self) -> InputSnapshot:
        with self._lock:
            snapshot = InputSnapshot(self._keys, self._clicks, self._scrolls)
            self._keys = 0
            self._clicks = 0
            self._scrolls = 0
            return snapshot

    def start(self) -> None:
        try:
            from pynput import keyboard, mouse

            keyboard_listener = keyboard.Listener(
                on_press=lambda _key: self.record_key()
            )
            mouse_listener = mouse.Listener(
                on_click=lambda _x, _y, _button, _pressed: (
                    self.record_click() if _pressed else None
                ),
                on_scroll=lambda _x, _y, _dx, _dy: self.record_scroll(),
            )
            keyboard_listener.start()
            mouse_listener.start()
            self._listeners = [keyboard_listener, mouse_listener]
        except (ImportError, OSError, RuntimeError):
            return

    def stop(self) -> None:
        for listener in self._listeners:
            listener.stop()
        self._listeners.clear()
