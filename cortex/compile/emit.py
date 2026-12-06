from cortex.compile.frames import compile_frames
from cortex.models import FramePayload


def emit_activity_frames(frames: list[FramePayload]) -> str:
    """Emit deterministic, measured-only activity-frame JSON."""
    return compile_frames(frames)
