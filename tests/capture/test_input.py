import time

from cortex.capture.input import InputCounter


def test_input_counter_records_counts_only() -> None:
    pauses: list[None] = []
    counter = InputCounter(
        key_pause_seconds=0.01,
        on_key_pause=lambda: pauses.append(None),
    )

    counter.record_key()
    time.sleep(0.02)
    counter.record_key()
    counter.record_click()
    counter.record_scroll()

    snapshot = counter.snapshot_and_reset()

    assert snapshot.keys == 2
    assert snapshot.clicks == 1
    assert snapshot.scrolls == 1
    assert pauses == [None]
    assert counter.snapshot_and_reset().keys == 0
