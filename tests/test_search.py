from datetime import UTC, datetime, timedelta

from cortex.compile.search import rank_episode_rows


def test_search_ranks_the_known_semantic_match_first() -> None:
    started_at = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
    rows = [
        (
            "Visual Studio Code",
            started_at,
            started_at + timedelta(minutes=5),
            "Worked on an array algorithm",
            "[1,0]",
        ),
        (
            "Google Chrome",
            started_at + timedelta(hours=1),
            started_at + timedelta(hours=1, minutes=5),
            "Read a cooking recipe",
            "[0,1]",
        ),
    ]

    hits = rank_episode_rows(rows, [1.0, 0.0], top_k=1)

    assert len(hits) == 1
    assert hits[0].app_name == "Visual Studio Code"
    assert hits[0].summary_text == "Worked on an array algorithm"
    assert hits[0].score == 1.0
