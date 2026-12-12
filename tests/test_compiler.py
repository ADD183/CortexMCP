from datetime import UTC, datetime, timedelta
from uuid import uuid4

from cortex.compile.emit import emit_activity_frames
from cortex.compile.entities import normalize_app_name, strip_title_suffix
from cortex.compile.episodes import compile_episodes, serialize_episodes
from cortex.compile.runner import load_frames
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
        frame_id=minute + 1,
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


def test_app_switch_starts_a_new_episode_within_flicker_window() -> None:
    first = frame(0)
    second = FramePayload(
        captured_at=first.captured_at + timedelta(seconds=5),
        app_name="code.exe",
        window_title="main.py - Visual Studio Code",
        url=None,
        device_name=first.device_name,
        text=first.text,
        input_counts=first.input_counts,
        frame_id=2,
    )

    episodes = compile_episodes([first, second])

    assert [episode.app_name for episode in episodes] == [
        "Google Chrome",
        "Visual Studio Code",
    ]


def test_title_change_within_same_app_keeps_flicker_merge() -> None:
    first = frame(0)
    second = FramePayload(
        captured_at=first.captured_at + timedelta(seconds=5),
        app_name=first.app_name,
        window_title="Updated project - Google Chrome",
        url=first.url,
        device_name=first.device_name,
        text=first.text,
        input_counts=first.input_counts,
        frame_id=2,
    )

    assert len(compile_episodes([first, second])) == 1


def test_episode_compilation_is_deterministic_and_has_evidence() -> None:
    frames = [frame(0), frame(1), frame(2)]

    first = serialize_episodes(compile_episodes(frames))
    repeated = serialize_episodes(compile_episodes(list(reversed(frames))))
    episode = compile_episodes(frames)[0]

    assert first == repeated
    assert episode.evidence_from == 1
    assert episode.evidence_to == 3
    assert episode.frame_ids == (1, 2, 3)
    assert episode.duration_seconds == 90
    assert "Keywords: redacted" in episode.summary_text


def test_episode_compilation_requires_persisted_frame_ids() -> None:
    source = frame(0)
    frame_without_id = FramePayload(
        captured_at=source.captured_at,
        app_name=source.app_name,
        window_title=source.window_title,
        url=source.url,
        device_name=source.device_name,
        text=source.text,
        input_counts=source.input_counts,
    )

    try:
        compile_episodes([frame_without_id])
    except ValueError as exc:
        assert "persisted frame IDs" in str(exc)
    else:
        raise AssertionError("compilation must require source frame IDs")


def test_database_compile_writes_episodes_from_redacted_frame_rows() -> None:
    from cortex.compile.runner import compile_database_frames

    class FrameReader:
        def rows(self, _query: str, _params=()):
            return [
                (
                    51,
                    datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
                    "code.exe",
                    "main.py - Visual Studio Code",
                    None,
                    "DISPLAY1",
                    "redacted implementation keyword",
                    3,
                    1,
                    0,
                    "aryan",
                    None,
                    2,
                )
            ]

    class EpisodeSink:
        def __init__(self) -> None:
            self.episodes = []

        def write_episode(self, episode) -> int:
            self.episodes.append(episode)
            return 7

    sink = EpisodeSink()
    frame_count, episode_count = compile_database_frames(FrameReader(), sink)

    assert (frame_count, episode_count) == (1, 1)
    assert sink.episodes[0].evidence_from == 51
    assert sink.episodes[0].evidence_to == 51
    assert "redacted" in sink.episodes[0].summary_text


def test_load_frames_scopes_to_session_and_preserves_metadata() -> None:
    session_id = uuid4()

    class FrameReader:
        query = ""
        params = ()

        def rows(self, query: str, params=()):
            self.query = query
            self.params = params
            return [
                (
                    72,
                    datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
                    "code.exe",
                    "main.py - Visual Studio Code",
                    None,
                    "DISPLAY1",
                    "safe text",
                    1,
                    2,
                    3,
                    "aryan",
                    session_id,
                    4,
                )
            ]

    reader = FrameReader()
    frames = load_frames(reader, session_id)

    assert "WHERE session_id = %s" in reader.query
    assert reader.params == (session_id,)
    assert len(frames) == 1
    assert frames[0].user_id == "aryan"
    assert frames[0].session_id == session_id
    assert frames[0].redactions_applied == 4
