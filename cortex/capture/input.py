from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock, Timer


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
        on_click: Callable[[], None] | None = None,
        on_scroll: Callable[[], None] | None = None,
    ) -> None:
        self.key_pause_seconds = key_pause_seconds
        self.on_key_pause = on_key_pause
        self.on_click = on_click
        self.on_scroll = on_scroll
        self._keys = 0
        self._clicks = 0
        self._scrolls = 0
        self._lock = Lock()
        self._listeners = []
        self._key_pause_timer: Timer | None = None
        self._key_pause_generation = 0

    def record_key(self) -> None:
        with self._lock:
            self._keys += 1
            if self.on_key_pause is not None:
                self._key_pause_generation += 1
                if self._key_pause_timer is not None:
                    self._key_pause_timer.cancel()
                self._key_pause_timer = Timer(
                    self.key_pause_seconds,
                    self._notify_key_pause,
                    args=(self._key_pause_generation,),
                )
                self._key_pause_timer.daemon = True
                self._key_pause_timer.start()

    def record_click(self) -> None:
        with self._lock:
            self._clicks += 1
        if self.on_click is not None:
            self.on_click()

    def record_scroll(self) -> None:
        with self._lock:
            self._scrolls += 1
        if self.on_scroll is not None:
            self.on_scroll()

    def _notify_key_pause(self, generation: int) -> None:
        with self._lock:
            if generation != self._key_pause_generation:
                return
            self._key_pause_timer = None
        if self.on_key_pause is not None:
            self.on_key_pause()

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
            self._listeners = [keyboard_listener, mouse_listener]
            keyboard_listener.start()
            mouse_listener.start()
        except (ImportError, OSError, RuntimeError) as exc:
            for listener in self._listeners:
                listener.stop()
            self._listeners.clear()
            raise RuntimeError("Could not start global input listeners") from exc

    def stop(self) -> None:
        with self._lock:
            if self._key_pause_timer is not None:
                self._key_pause_timer.cancel()
                self._key_pause_timer = None
                self._key_pause_generation += 1
        for listener in self._listeners:
            listener.stop()
        self._listeners.clear()
