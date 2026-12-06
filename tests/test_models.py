from datetime import UTC, datetime

from cortex.models import FramePayload, InputCounts


def test_frame_payload_keeps_tier_one_fields_separate() -> None:
    frame = FramePayload(
        captured_at=datetime.now(UTC),
        app_name="Google Chrome",
        window_title="Example",
        url="https://example.com",
        device_name="DISPLAY1",
        text="redacted text",
        input_counts=InputCounts(keys=4, clicks=2, scrolls=1),
        inferred={"intent": {"value": "research", "confidence": "medium"}},
    )

    assert frame.app_name == "Google Chrome"
    assert frame.inferred["intent"]["confidence"] == "medium"
