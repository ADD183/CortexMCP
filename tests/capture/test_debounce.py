from cortex.capture.debounce import CaptureDebouncer


def test_capture_debounce_rejects_burst() -> None:
    debouncer = CaptureDebouncer(minimum_seconds=2)

    assert debouncer.should_capture() is True
    assert debouncer.should_capture() is False


def test_capture_interval_allows_next_capture_after_five_seconds(monkeypatch) -> None:
    import cortex.capture.debounce as debounce_module

    now = 0.0
    monkeypatch.setattr(debounce_module, "monotonic", lambda: now)
    debouncer = CaptureDebouncer(minimum_seconds=5)

    assert debouncer.should_capture() is True
    now = 4.9
    assert debouncer.should_capture() is False
    now = 5.0
    assert debouncer.should_capture() is True
