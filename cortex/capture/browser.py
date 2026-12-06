from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit


@dataclass(frozen=True)
class BrowserMetadata:
    url: str | None
    source: str


BrowserUrlReader = Callable[[int], str | None]


CHROME_PROCESSES = {
    "chrome.exe",
    "msedge.exe",
}


def is_supported_browser(process_name: str) -> bool:
    return process_name.strip().lower() in CHROME_PROCESSES


def sanitize_browser_url(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    parsed = urlsplit(value)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    # Query strings and fragments commonly contain tokens or personal identifiers.
    return urlunsplit(
        (parsed.scheme.lower(), parsed.netloc.lower(), parsed.path, "", "")
    )


def read_browser_url(hwnd: int) -> str | None:
    """Read the Chrome or Edge address-bar value via Windows UI Automation."""
    try:
        from pywinauto import Desktop

        def control_value(control: object) -> str | None:
            for accessor in (
                lambda: control.iface_value.CurrentValue,
                lambda: control.get_value(),
                lambda: control.legacy_properties().get("Value"),
            ):
                try:
                    value = accessor()
                    if isinstance(value, str):
                        return value
                except (AttributeError, OSError, RuntimeError):
                    continue
            return None

        window = Desktop(backend="uia").window(handle=hwnd)
        for control in window.descendants(control_type="Edit"):
            sanitized = sanitize_browser_url(control_value(control))
            if sanitized:
                return sanitized
    except (ImportError, OSError, RuntimeError):
        return None
    return None


def resolve_browser_metadata(
    process_name: str,
    window_title: str,
    hwnd: int,
    url_reader: BrowserUrlReader = read_browser_url,
) -> BrowserMetadata:
    if not is_supported_browser(process_name):
        return BrowserMetadata(url=None, source="not_browser")

    url = sanitize_browser_url(url_reader(hwnd))
    if url:
        return BrowserMetadata(url=url, source="browser_url")

    # The title remains measured window metadata; no URL-derived text is invented.
    return BrowserMetadata(url=None, source="title_fallback")
