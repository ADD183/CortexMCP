from datetime import UTC, datetime, timedelta

from cortex.models import FramePayload, InputCounts

SYNTHETIC_ACTIVITIES: tuple[tuple[str, str, str | None, str], ...] = (
    (
        "Google Chrome",
        "Sprint plan - project example",
        "https://example.test/planning",
        "Sprint review notes and task estimates",
    ),
    (
        "Visual Studio Code",
        "main.py - CortexMCP",
        None,
        "Function-oriented Python implementation",
    ),
    (
        "Microsoft Edge",
        "Architecture diagrams",
        "https://example.test/docs",
        "System components and local data flow",
    ),
)


def generate_synthetic_frames(count: int) -> list[FramePayload]:
    if count < 0:
        raise ValueError("count must be non-negative")

    base = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
    frames: list[FramePayload] = []
    for index in range(count):
        app_name, title, url, text = SYNTHETIC_ACTIVITIES[
            index % len(SYNTHETIC_ACTIVITIES)
        ]
        frames.append(
            FramePayload(
                captured_at=base + timedelta(minutes=index),
                app_name=app_name,
                window_title=f"{title} #{index + 1}",
                url=url,
                device_name="DISPLAY1",
                text=text,
                input_counts=InputCounts(
                    keys=(index % 11),
                    clicks=(index % 5),
                    scrolls=(index % 3),
                ),
                perceptual_hash=f"synthetic-{index:08d}",
                inferred={
                    "activity": {
                        "value": "work",
                        "confidence": "speculative",
                        "evidence": "synthetic fixture",
                    }
                },
            )
        )
    return frames
