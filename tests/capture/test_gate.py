from PIL import Image

from cortex.capture.gate import capture_if_allowed
from cortex.capture.window import ActiveWindow
from cortex.privacy.exclusions import ExclusionEngine


def test_excluded_app_is_rejected_before_screenshot_capture() -> None:
    calls = []
    window = ActiveWindow(1, "KeePass.exe", "KeePass.exe", "Vault", "DISPLAY1")
    exclusions = ExclusionEngine(
        blocked_apps={"keepass"},
        blocked_domains=(),
        blocked_domain_substrings=(),
        blocked_title_keywords=(),
    )

    image, reason = capture_if_allowed(
        window,
        exclusions,
        lambda: calls.append("captured") or Image.new("RGB", (1, 1)),
    )

    assert image is None
    assert reason == "app"
    assert calls == []


def test_excluded_domain_is_rejected_before_screenshot_capture() -> None:
    calls = []
    window = ActiveWindow(
        1,
        "chrome.exe",
        "chrome.exe",
        "Banking",
        "DISPLAY1",
        "https://portal.chase.com/account",
    )
    exclusions = ExclusionEngine(
        blocked_apps=(),
        blocked_domains={"chase.com"},
        blocked_domain_substrings=(),
        blocked_title_keywords=(),
    )

    image, reason = capture_if_allowed(
        window,
        exclusions,
        lambda: calls.append("captured") or Image.new("RGB", (1, 1)),
    )

    assert image is None
    assert reason == "domain"
    assert calls == []
