from cortex.capture.window import WinEventWatcher


def test_window_watcher_accepts_foreground_events() -> None:
    assert WinEventWatcher._is_relevant_event(
        WinEventWatcher.EVENT_SYSTEM_FOREGROUND,
        hwnd=123,
        object_id=1,
        child_id=2,
    )


def test_window_watcher_accepts_only_top_level_title_changes() -> None:
    assert WinEventWatcher._is_relevant_event(
        WinEventWatcher.EVENT_OBJECT_NAMECHANGE,
        hwnd=123,
        object_id=0,
        child_id=0,
    )
    assert not WinEventWatcher._is_relevant_event(
        WinEventWatcher.EVENT_OBJECT_NAMECHANGE,
        hwnd=123,
        object_id=1,
        child_id=0,
    )


def test_window_watcher_ignores_events_without_a_window() -> None:
    assert not WinEventWatcher._is_relevant_event(
        WinEventWatcher.EVENT_SYSTEM_FOREGROUND,
        hwnd=0,
        object_id=0,
        child_id=0,
    )
