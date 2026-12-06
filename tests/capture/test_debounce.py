from cortex.capture.debounce import CaptureDebouncer


def test_capture_debounce_rejects_burst() -> None:
    debouncer = CaptureDebouncer(minimum_seconds=2)

    assert debouncer.should_capture() is True
    assert debouncer.should_capture() is False
