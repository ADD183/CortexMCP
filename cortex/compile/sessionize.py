from collections.abc import Iterable

from cortex.compile._time import FLICKER_MERGE_SECONDS, SESSION_GAP_SECONDS
from cortex.models import FramePayload


def sessionize(frames: Iterable[FramePayload]) -> list[list[FramePayload]]:
    ordered = sorted(frames, key=lambda frame: frame.captured_at)
    sessions: list[list[FramePayload]] = []
    current: list[FramePayload] = []

    for frame in ordered:
        if not current:
            current = [frame]
            continue

        previous = current[-1]
        gap = (frame.captured_at - previous.captured_at).total_seconds()
        same_identity = (
            frame.app_name == previous.app_name
            and frame.window_title == previous.window_title
            and frame.url == previous.url
            and frame.user_id == previous.user_id
            and frame.session_id == previous.session_id
        )
        same_app_session = (
            frame.app_name == previous.app_name
            and frame.user_id == previous.user_id
            and frame.session_id == previous.session_id
        )
        if gap <= SESSION_GAP_SECONDS and (
            same_identity
            or (same_app_session and gap <= FLICKER_MERGE_SECONDS)
        ):
            current.append(frame)
        else:
            sessions.append(current)
            current = [frame]

    if current:
        sessions.append(current)
    return sessions
