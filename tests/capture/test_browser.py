from cortex.capture.browser import (
    resolve_browser_metadata,
    sanitize_browser_url,
)


def test_chrome_url_reader_returns_sanitized_url() -> None:
    metadata = resolve_browser_metadata(
        "chrome.exe",
        "Inbox - Google Chrome",
        123,
        url_reader=lambda _hwnd: "https://mail.example.test/inbox?token=secret#private",
    )

    assert metadata.url == "https://mail.example.test/inbox"
    assert metadata.source == "browser_url"
    assert "secret" not in metadata.url


def test_edge_uses_title_fallback_when_url_is_unavailable() -> None:
    metadata = resolve_browser_metadata(
        "msedge.exe",
        "Architecture diagram - Microsoft Edge",
        456,
        url_reader=lambda _hwnd: None,
    )

    assert metadata.url is None
    assert metadata.source == "title_fallback"


def test_non_browser_has_no_invented_url() -> None:
    metadata = resolve_browser_metadata(
        "code.exe",
        "browser.py - Visual Studio Code",
        789,
        url_reader=lambda _hwnd: "https://example.test",
    )

    assert metadata.url is None
    assert metadata.source == "not_browser"


def test_url_with_non_http_scheme_is_rejected() -> None:
    assert sanitize_browser_url("file:///C:/private/file") is None
    assert sanitize_browser_url("chrome://settings") is None
