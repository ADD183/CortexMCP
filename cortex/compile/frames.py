import json
from collections.abc import Iterable

from cortex.compile._time import SCHEMA_VERSION, elapsed_seconds
from cortex.compile.entities import normalize_app_name, parse_domain, strip_title_suffix
from cortex.compile.sessionize import sessionize
from cortex.models import FramePayload


def compile_frames(frames: Iterable[FramePayload]) -> str:
    sessions = sessionize(frames)
    compiled = []
    for session_index, session in enumerate(sessions, start=1):
        first = session[0]
        last = session[-1]
        app_name = normalize_app_name(first.app_name)
        window_title = strip_title_suffix(first.window_title)
        compiled.append(
            {
                "schema_version": SCHEMA_VERSION,
                "session": session_index,
                "app": app_name,
                "title": window_title,
                "domain": parse_domain(first.url),
                "started_at": first.captured_at.isoformat(),
                "ended_at": last.captured_at.isoformat(),
                "dwell_seconds": elapsed_seconds(
                    first.captured_at,
                    last.captured_at,
                ),
                "key_count": sum(frame.input_counts.keys for frame in session),
                "click_count": sum(frame.input_counts.clicks for frame in session),
                "scroll_count": sum(frame.input_counts.scrolls for frame in session),
            }
        )
    return json.dumps(
        compiled,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
