from datetime import UTC, datetime, timedelta

from cortex.compile.emit import emit_activity_frames
from cortex.compile.entities import normalize_app_name, strip_title_suffix
from cortex.models import FramePayload, InputCounts


def frame(
    minute: int,
    app_name: str = "chrome.exe",
    title: str = "Project plan - Google Chrome",
    url: str | None = "https://example.test/planning",
) -> FramePayload:
    return FramePayload(
        captured_at=datetime(2026, 12, 4, 9, minute, tzinfo=UTC),
        app_name=app_name,
        window_title=title,
        url=url,
        device_name="DISPLAY1",
        text="redacted text",
        input_counts=InputCounts(keys=2, clicks=1, scrolls=1),
    )


def test_compile_output_is_byte_identical() -> None:
    frames = [frame(0), frame(1), frame(2)]

    assert emit_activity_frames(frames) == emit_activity_frames(list(reversed(frames)))


def test_compiler_normalizes_app_and_title() -> None:
    assert normalize_app_name("chrome.exe") == "Google Chrome"
    assert normalize_app_name("code.exe") == "Visual Studio Code"
    assert strip_title_suffix("Project plan - Google Chrome") == "Project plan"


def test_compiler_caps_dwell_and_sums_measured_counts() -> None:
    first = frame(0)
    second = FramePayload(
        captured_at=first.captured_at + timedelta(seconds=120),
        app_name=first.app_name,
        window_title=first.window_title,
        url=first.url,
        device_name=first.device_name,
        text=first.text,
        input_counts=first.input_counts,
    )
    frames = [first, second]
    output = emit_activity_frames(frames)

    assert '"dwell_seconds":90' in output
    assert '"key_count":4' in output
    assert '"click_count":2' in output


def test_session_gap_starts_a_new_activity() -> None:
    first = frame(0)
    second = frame(20)
    second = FramePayload(
        captured_at=second.captured_at + timedelta(minutes=20),
        app_name="code.exe",
        window_title="main.py - Visual Studio Code",
        url=None,
        device_name="DISPLAY1",
        text="redacted text",
        input_counts=second.input_counts,
    )

    output = emit_activity_frames([first, second])

    assert '"session":1' in output
    assert '"session":2' in output
