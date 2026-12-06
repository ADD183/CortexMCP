from collections.abc import Callable
from dataclasses import dataclass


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


def poll_foreground_changes(
    callback: Callable[[ActiveWindow], None],
    interval_seconds: float = 0.25,
) -> None:
    """Fallback foreground poller for systems where WinEventHook setup fails."""
    import time

    previous: tuple[int, str] | None = None
    while True:
        active = get_foreground_window()
        if active:
            identity = (active.hwnd, active.title)
            if identity != previous:
                previous = identity
                callback(active)
        time.sleep(interval_seconds)
