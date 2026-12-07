from collections.abc import Callable
from re import Pattern

from PIL import Image

from cortex.capture.window import ActiveWindow
from cortex.privacy.exclusions import ExclusionEngine


def capture_if_allowed(
    window: ActiveWindow,
    exclusions: ExclusionEngine,
    capture: Callable[[], Image.Image],
    blocklist_patterns: tuple[Pattern[str], ...] = (),
) -> tuple[Image.Image | None, str | None]:
    result = exclusions.check(
        window.process_name,
        window.url,
        window.title,
        blocklist_patterns,
    )
    if result.blocked:
        return None, result.reason
    return capture(), None
