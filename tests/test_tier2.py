import json
from datetime import UTC, datetime, timedelta
from urllib.error import URLError

from cortex.compile.runner import compile_database_frames
from cortex.compile.tier2 import (
    OllamaTier2Labeler,
    create_tier2_labeler,
)
from cortex.config import Settings
from cortex.models import Episode, FramePayload, InputCounts


def _episode() -> Episode:
    started_at = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
    return Episode(
        started_at=started_at,
        ended_at=started_at + timedelta(seconds=5),
        app_name="Visual Studio Code",
        window_title="main.py",
        summary_text="App: Visual Studio Code | Keywords: pipeline",
        frame_ids=(10, 11),
        evidence_from=10,
        evidence_to=11,
    )


def _frame(frame_id: int, text: str) -> FramePayload:
    return FramePayload(
        captured_at=datetime(2026, 12, 4, 9, 0, tzinfo=UTC),
        app_name="code.exe",
        window_title="main.py",
        url=None,
        device_name="DISPLAY1",
        text=text,
        input_counts=InputCounts(),
        frame_id=frame_id,
    )


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        return None

    def read(self) -> bytes:
        return self.body


def test_tier2_labeler_sends_episode_frames_and_validates_model_evidence(
    monkeypatch,
) -> None:
    response = {
        "intent_label": "Review implementation",
        "factual_summary": "Reviewed user0@example.test and updated the pipeline.",
        "confidence": "high",
        "evidence_frame_ids": [10, 999],
    }
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request, timeout))
        return FakeResponse(
            json.dumps({"response": json.dumps(response)}).encode("utf-8")
        )

    monkeypatch.setattr("cortex.compile.tier2.urlopen", fake_urlopen)
    labeler = OllamaTier2Labeler("http://127.0.0.1:11434", "qwen2.5:1.5b")
    labels = labeler.infer(
        _episode(),
        [
            _frame(10, "Reviewed the capture pipeline."),
            _frame(11, "Updated tests for user0@example.test."),
            _frame(12, "Unrelated frame text."),
        ],
    )

    request, timeout = calls[0]
    payload = json.loads(request.data)
    prompt = json.loads(payload["prompt"])
    assert request.full_url == "http://127.0.0.1:11434/api/generate"
    assert timeout == 45
    assert payload["model"] == "qwen2.5:1.5b"
    assert payload["format"]["required"] == [
        "intent",
        "summary",
        "confidence",
        "evidence_frame_ids",
    ]
    assert [frame["frame_id"] for frame in prompt["frames"]] == [10, 11]
    assert "Unrelated frame text." not in request.data.decode("utf-8")
    assert "user0@example.test" not in request.data.decode("utf-8")
    assert "[REDACTED]" in request.data.decode("utf-8")
    assert labels == {
        "tier": "Tier-2 Inferred",
        "intent": "Review implementation",
        "summary": "Reviewed [REDACTED] and updated the pipeline.",
        "confidence": "high",
        "evidence": {"frame_ids": [10]},
    }


def test_tier2_labeler_ignores_invalid_evidence(monkeypatch) -> None:
    response = {
        "intent": "Review implementation",
        "summary": "Reviewed the pipeline.",
        "confidence": "medium",
        "evidence_frame_ids": [999],
    }
    monkeypatch.setattr(
        "cortex.compile.tier2.urlopen",
        lambda *_args, **_kwargs: FakeResponse(
            json.dumps({"response": json.dumps(response)}).encode("utf-8")
        ),
    )

    result = OllamaTier2Labeler(
        "http://localhost:11434",
        "qwen2.5:1.5b",
    ).infer(_episode(), [_frame(10, "Review the pipeline.")])

    assert result is None


def test_tier2_labeler_skips_nonlocal_ollama_and_caches_connection_failure(
    monkeypatch,
) -> None:
    calls = []

    def fail_urlopen(*_args, **_kwargs):
        calls.append(True)
        raise URLError("Ollama is unavailable")

    monkeypatch.setattr("cortex.compile.tier2.urlopen", fail_urlopen)
    frames = [_frame(10, "Review the pipeline.")]

    remote = OllamaTier2Labeler("https://example.com", "qwen2.5:1.5b")
    assert remote.infer(_episode(), frames) is None
    assert calls == []

    local = OllamaTier2Labeler("http://127.0.0.1:11434", "qwen2.5:1.5b")
    assert local.infer(_episode(), frames) is None
    assert local.infer(_episode(), frames) is None
    assert calls == [True]


def test_tier2_labeler_is_off_by_default_and_opt_in() -> None:
    disabled = Settings(_env_file=None, tier2_enabled=False)
    enabled = Settings(_env_file=None, tier2_enabled=True)

    assert create_tier2_labeler(disabled) is None
    assert isinstance(create_tier2_labeler(enabled), OllamaTier2Labeler)


def test_compile_runner_persists_optional_tier2_labels() -> None:
    timestamp = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)

    class FrameReader:
        def rows(self, _query: str, _params=()):
            return [
                (
                    10,
                    timestamp,
                    "code.exe",
                    "main.py - Visual Studio Code",
                    None,
                    "DISPLAY1",
                    "Review the capture pipeline.",
                    0,
                    0,
                    0,
                    "aryan",
                    None,
                    0,
                )
            ]

    class EpisodeWriter:
        def __init__(self) -> None:
            self.episodes = []

        def write_episode(self, episode) -> int:
            self.episodes.append(episode)
            return 1

    class Labeler:
        def infer(self, episode, frames):
            assert episode.frame_ids == (10,)
            assert [frame.frame_id for frame in frames] == [10]
            return {
                "tier": "Tier-2 Inferred",
                "intent": "Review pipeline",
                "summary": "Reviewed the capture pipeline.",
                "confidence": "high",
                "evidence": {"frame_ids": [10]},
            }

    writer = EpisodeWriter()
    result = compile_database_frames(
        FrameReader(),
        writer,
        tier2_labeler=Labeler(),
    )

    assert result == (1, 1)
    assert writer.episodes[0].inferred["tier"] == "Tier-2 Inferred"


def test_compile_runner_stores_tier1_when_tier2_is_unavailable() -> None:
    timestamp = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)

    class FrameReader:
        def rows(self, _query: str, _params=()):
            return [
                (
                    10,
                    timestamp,
                    "code.exe",
                    "main.py - Visual Studio Code",
                    None,
                    "DISPLAY1",
                    "Review the capture pipeline.",
                    0,
                    0,
                    0,
                    "aryan",
                    None,
                    0,
                )
            ]

    class EpisodeWriter:
        def __init__(self) -> None:
            self.episodes = []

        def write_episode(self, episode) -> int:
            self.episodes.append(episode)
            return 1

    class UnavailableLabeler:
        def infer(self, _episode, _frames):
            return None

    writer = EpisodeWriter()
    result = compile_database_frames(
        FrameReader(),
        writer,
        tier2_labeler=UnavailableLabeler(),
    )

    assert result == (1, 1)
    assert writer.episodes[0].inferred == {}
