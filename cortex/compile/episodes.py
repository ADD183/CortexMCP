import json
import re
from collections import Counter
from collections.abc import Iterable
from datetime import datetime

from cortex.compile._time import elapsed_seconds
from cortex.compile.entities import normalize_app_name, parse_domain, strip_title_suffix
from cortex.compile.sessionize import sessionize
from cortex.models import Episode, FramePayload
from cortex.privacy.redaction import redact_sensitive_text

_WORD_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9+#._-]{2,}")
_STOP_WORDS = frozenset(
    {
        "about",
        "after",
        "also",
        "and",
        "are",
        "but",
        "can",
        "com",
        "for",
        "from",
        "have",
        "http",
        "https",
        "into",
        "its",
        "not",
        "that",
        "the",
        "this",
        "was",
        "were",
        "with",
        "www",
    }
)


def _redacted(value: str) -> str:
    return redact_sensitive_text(value).text.strip()


def _top_values(values: Iterable[str], limit: int = 3) -> tuple[str, ...]:
    counts = Counter(value for value in values if value)
    ordered = sorted(
        counts,
        key=lambda value: (-counts[value], value.casefold(), value),
    )
    return tuple(ordered[:limit])


def _keywords(frames: list[FramePayload], limit: int = 5) -> tuple[str, ...]:
    counts = Counter(
        token.casefold()
        for frame in frames
        for token in _WORD_PATTERN.findall(frame.text)
        if token.casefold() not in _STOP_WORDS
    )
    ordered = sorted(counts, key=lambda token: (-counts[token], token))
    return tuple(ordered[:limit])


def _summary_text(
    app_name: str,
    site: str | None,
    page_labels: tuple[str, ...],
    top_window_titles: tuple[str, ...],
    duration_seconds: int,
    keywords: tuple[str, ...],
) -> str:
    fields = (
        f"App: {app_name}",
        f"Site: {site or 'not available'}",
        f"Page labels: {', '.join(page_labels) or 'not available'}",
        f"Top window titles: {', '.join(top_window_titles) or 'not available'}",
        f"Duration: {duration_seconds} seconds",
        f"Keywords: {', '.join(keywords) or 'not available'}",
    )
    return _redacted(" | ".join(fields))


def compile_episodes(frames: Iterable[FramePayload]) -> list[Episode]:
    episodes: list[Episode] = []
    for session in sessionize(frames):
        if any(frame.frame_id is None for frame in session):
            raise ValueError("episode compilation requires persisted frame IDs")
        first = session[0]
        last = session[-1]
        frame_ids = tuple(int(frame.frame_id) for frame in session)
        app_name = _redacted(normalize_app_name(first.app_name))
        titles = tuple(_redacted(frame.window_title) for frame in session)
        page_labels = _top_values(
            strip_title_suffix(title) for title in titles
        )
        top_window_titles = _top_values(titles)
        sites = _top_values(
            domain
            for frame in session
            if (domain := parse_domain(frame.url)) is not None
        )
        site = sites[0] if sites else None
        duration_seconds = elapsed_seconds(first.captured_at, last.captured_at)
        keywords = _keywords(session)
        summary_text = _summary_text(
            app_name,
            site,
            page_labels,
            top_window_titles,
            duration_seconds,
            keywords,
        )
        episodes.append(
            Episode(
                started_at=first.captured_at,
                ended_at=last.captured_at,
                app_name=app_name,
                window_title=top_window_titles[0] if top_window_titles else "",
                summary_text=summary_text,
                frame_ids=frame_ids,
                evidence_from=frame_ids[0],
                evidence_to=frame_ids[-1],
                site=site,
                page_labels=page_labels,
                top_window_titles=top_window_titles,
                duration_seconds=duration_seconds,
                user_id=first.user_id,
                session_id=first.session_id,
                redactions_applied=sum(
                    frame.redactions_applied for frame in session
                ),
            )
        )
    return episodes


def serialize_episodes(episodes: Iterable[Episode]) -> str:
    serialized = [
        {
            "app_name": episode.app_name,
            "duration_seconds": episode.duration_seconds,
            "ended_at": episode.ended_at.isoformat(),
            "evidence_from": episode.evidence_from,
            "evidence_to": episode.evidence_to,
            "frame_ids": list(episode.frame_ids),
            "page_labels": list(episode.page_labels),
            "site": episode.site,
            "started_at": episode.started_at.isoformat(),
            "summary_text": episode.summary_text,
            "top_window_titles": list(episode.top_window_titles),
            "user_id": episode.user_id,
            "session_id": (
                str(episode.session_id) if episode.session_id is not None else None
            ),
            "redactions_applied": episode.redactions_applied,
        }
        for episode in episodes
    ]
    return json.dumps(
        serialized,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    )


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
    title = _redacted(window_title)
    safe_app_name = _redacted(app_name)
    duration_seconds = elapsed_seconds(started_at, ended_at)
    return Episode(
        started_at=started_at,
        ended_at=ended_at,
        app_name=safe_app_name,
        window_title=title,
        summary_text=_summary_text(
            safe_app_name,
            None,
            (strip_title_suffix(title),),
            (title,),
            duration_seconds,
            (),
        ),
        frame_ids=(first_frame_id, last_frame_id),
        evidence_from=first_frame_id,
        evidence_to=last_frame_id,
        page_labels=(strip_title_suffix(title),),
        top_window_titles=(title,),
        duration_seconds=duration_seconds,
    )
