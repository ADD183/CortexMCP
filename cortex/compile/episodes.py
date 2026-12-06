from datetime import datetime

from cortex.models import Episode


def episode_from_window(
    started_at: datetime,
    ended_at: datetime,
    app_name: str,
    window_title: str,
    first_frame_id: int,
    last_frame_id: int,
) -> Episode:
    if last_frame_id < first_frame_id:
        raise ValueError("episode frame evidence is out of range")
    return Episode(
        started_at=started_at,
        ended_at=ended_at,
        app_name=app_name,
        window_title=window_title,
        summary=f"{app_name}: {window_title}",
        frame_ids=(first_frame_id, last_frame_id),
    )
