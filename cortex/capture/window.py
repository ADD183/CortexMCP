import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from threading import Event, Thread


@dataclass(frozen=True)
class ActiveWindow:
    hwnd: int
    process_name: str
    app_name: str
    title: str
    device_name: str
    url: str | None = None


def enable_dpi_awareness() -> bool:
    """Set per-monitor DPI awareness where supported on Windows."""
    try:
        import ctypes

        if hasattr(ctypes, "windll"):
            result = ctypes.windll.shcore.SetProcessDpiAwareness(2)
            return result in (0, -2147024895)
    except (AttributeError, OSError):
        return False
    return False


def get_foreground_window() -> ActiveWindow | None:
    """Read foreground-window metadata through Win32 APIs."""
    try:
        import ctypes
        from ctypes import wintypes

        import psutil

        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None

        length = user32.GetWindowTextLengthW(hwnd)
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)

        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        try:
            process_name = psutil.Process(pid.value).name()
        except (psutil.Error, OSError):
            process_name = "unknown"

        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))

        from cortex.capture.browser import resolve_browser_metadata

        browser = resolve_browser_metadata(process_name, buffer.value, int(hwnd))

        return ActiveWindow(
            hwnd=int(hwnd),
            process_name=process_name,
            app_name=process_name,
            title=buffer.value,
            device_name=_monitor_name_for_window(hwnd),
            url=browser.url,
        )
    except (AttributeError, ImportError, OSError):
        return None


def _monitor_name_for_window(_hwnd: int) -> str:
    try:
        import win32api

        monitor = win32api.MonitorFromWindow(_hwnd, 2)
        info = win32api.GetMonitorInfo(monitor)
        device = str(info.get("Device", ""))
        return device or "PRIMARY"
    except (ImportError, OSError, RuntimeError):
        return "PRIMARY"


class WinEventWatcher:
    """Notify on foreground-window and top-level window-title changes."""

    EVENT_SYSTEM_FOREGROUND = 0x0003
    EVENT_OBJECT_NAMECHANGE = 0x800C
    WM_QUIT = 0x0012

    def __init__(self, callback: Callable[[], None]) -> None:
        self.callback = callback
        self._ready = Event()
        self._startup_error: Exception | None = None
        self._thread: Thread | None = None

    @classmethod
    def _is_relevant_event(
        cls,
        event: int,
        hwnd: int,
        object_id: int,
        child_id: int,
    ) -> bool:
        return bool(hwnd) and (
            event == cls.EVENT_SYSTEM_FOREGROUND
            or (
                event == cls.EVENT_OBJECT_NAMECHANGE
                and object_id == 0
                and child_id == 0
            )
        )

    def start(self) -> None:
        if sys.platform != "win32":
            raise RuntimeError("WinEventWatcher requires Windows")
        self._thread = Thread(target=self._run, name="win-event-watcher", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=5):
            raise TimeoutError("Timed out starting the Win32 event watcher")
        if self._startup_error is not None:
            raise RuntimeError("Could not start the Win32 event watcher") from (
                self._startup_error
            )

    def stop(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            return
        thread_id = self._thread.native_id
        if thread_id is None:
            raise RuntimeError("Win32 event watcher has no native thread ID")

        import ctypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        posted = user32.PostThreadMessageW(
            thread_id,
            self.WM_QUIT,
            0,
            0,
        )
        if not posted:
            raise ctypes.WinError(ctypes.get_last_error())
        self._thread.join(timeout=5)
        if self._thread.is_alive():
            raise TimeoutError("Win32 event watcher did not stop")

    def _run(self) -> None:
        import ctypes
        from ctypes import wintypes

        logger = logging.getLogger(__name__)
        user32 = None
        hooks = []
        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
            callback_type = ctypes.WINFUNCTYPE(
                None,
                wintypes.HANDLE,
                wintypes.DWORD,
                wintypes.HWND,
                wintypes.LONG,
                wintypes.LONG,
                wintypes.DWORD,
                wintypes.DWORD,
            )
            user32.SetWinEventHook.argtypes = [
                wintypes.DWORD,
                wintypes.DWORD,
                wintypes.HMODULE,
                callback_type,
                wintypes.DWORD,
                wintypes.DWORD,
                wintypes.DWORD,
            ]
            user32.SetWinEventHook.restype = wintypes.HANDLE
            user32.UnhookWinEvent.argtypes = [wintypes.HANDLE]
            user32.UnhookWinEvent.restype = wintypes.BOOL
            user32.GetMessageW.argtypes = [
                ctypes.POINTER(wintypes.MSG),
                wintypes.HWND,
                wintypes.UINT,
                wintypes.UINT,
            ]
            user32.GetMessageW.restype = ctypes.c_int

            @callback_type
            def on_event(
                _hook: int,
                event: int,
                hwnd: int,
                object_id: int,
                child_id: int,
                _event_thread: int,
                _event_time: int,
            ) -> None:
                if self._is_relevant_event(event, hwnd, object_id, child_id):
                    self.callback()

            for event_id in (
                self.EVENT_SYSTEM_FOREGROUND,
                self.EVENT_OBJECT_NAMECHANGE,
            ):
                hook = user32.SetWinEventHook(
                    event_id,
                    event_id,
                    None,
                    on_event,
                    0,
                    0,
                    0,
                )
                if not hook:
                    raise ctypes.WinError(ctypes.get_last_error())
                hooks.append(hook)

            message = wintypes.MSG()
            user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
            self._ready.set()
            while True:
                result = user32.GetMessageW(ctypes.byref(message), None, 0, 0)
                if result == 0:
                    break
                if result == -1:
                    raise ctypes.WinError(ctypes.get_last_error())
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
        except Exception as exc:
            self._startup_error = exc
            self._ready.set()
            if self._thread is not None and self._thread.is_alive():
                logger.exception("Win32 event watcher stopped unexpectedly")
        finally:
            if user32 is not None:
                for hook in hooks:
                    user32.UnhookWinEvent(hook)
