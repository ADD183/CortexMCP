from uuid import uuid4

from psycopg.types.json import Jsonb

from cortex.db.ingest import IngestWriter
from cortex.db.synthetic import generate_synthetic_frames


class RecordingDatabase:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple[object, ...]]] = []

    def execute(self, query: str, params: tuple[object, ...] = ()) -> object:
        self.calls.append((query, params))
        return len(self.calls)


def test_ingest_writer_persists_structured_frame_fields() -> None:
    database = RecordingDatabase()
    writer = IngestWriter(database)
    frame = generate_synthetic_frames(1)[0]

    frame_id = writer.write_frame(frame)

    assert frame_id == 1
    assert len(database.calls) == 1
    query, params = database.calls[0]
    assert "INSERT INTO frames" in query
    assert params[2] == frame.app_name
    assert params[6] == frame.text
    assert params[7:10] == (
        frame.input_counts.keys,
        frame.input_counts.clicks,
        frame.input_counts.scrolls,
    )
    assert params[10] == frame.extraction_method
    assert params[11] == frame.ocr_confidence
    assert isinstance(params[13], Jsonb)
    assert params[13].obj == frame.inferred


def test_ingest_writer_stamps_user_session_and_redaction_count() -> None:
    database = RecordingDatabase()
    session_id = uuid4()
    writer = IngestWriter(database, user_id="aryan", session_id=session_id)
    frame = generate_synthetic_frames(1)[0]

    writer.write_frame(frame)

    _, params = database.calls[0]
    assert params[14:17] == ("aryan", session_id, frame.redactions_applied)


def test_synthetic_generator_is_deterministic_and_bounded() -> None:
    first = generate_synthetic_frames(25)
    second = generate_synthetic_frames(25)

    assert [(frame.app_name, frame.window_title) for frame in first] == [
        (frame.app_name, frame.window_title) for frame in second
    ]
    assert len(first) == 25
    assert generate_synthetic_frames(0) == []
