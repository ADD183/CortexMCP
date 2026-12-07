from threading import Event

from cortex.capture.input import InputCounter


def test_input_counter_records_counts_only() -> None:
    key_pause = Event()
    counter = InputCounter(
        key_pause_seconds=0.02,
        on_key_pause=key_pause.set,
    )

    counter.record_key()
    counter.record_click()
    counter.record_scroll()

    snapshot = counter.snapshot_and_reset()

    assert snapshot.keys == 1
    assert snapshot.clicks == 1
    assert snapshot.scrolls == 1
    assert key_pause.wait(timeout=1)
    assert counter.snapshot_and_reset().keys == 0
    counter.stop()


def test_input_events_request_captures() -> None:
    events: list[str] = []
    counter = InputCounter(
        on_click=lambda: events.append("click"),
        on_scroll=lambda: events.append("scroll"),
    )

    counter.record_click()
    counter.record_scroll()

    assert events == ["click", "scroll"]


def test_key_pause_timer_resets_after_each_keystroke() -> None:
    key_pause = Event()
    counter = InputCounter(key_pause_seconds=0.08, on_key_pause=key_pause.set)

    counter.record_key()
    assert not key_pause.wait(timeout=0.03)
    counter.record_key()

    assert key_pause.wait(timeout=1)
    assert counter.snapshot_and_reset().keys == 2
    counter.stop()
