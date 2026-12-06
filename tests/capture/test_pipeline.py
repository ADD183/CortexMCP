from PIL import Image

from cortex.capture.pipeline import BoundedCaptureQueue, CaptureJob, CapturePipeline
from cortex.capture.window import ActiveWindow
from cortex.models import ExtractionResult
from cortex.privacy.exclusions import ExclusionEngine


class StubExtractor:
    def extract(self, _image: object) -> ExtractionResult:
        return ExtractionResult(
            text="email secret@example.test", method="ocr", confidence=0.9
        )


class StubSink:
    def __init__(self) -> None:
        self.frames = []

    def write_frame(self, frame: object) -> int:
        self.frames.append(frame)
        return len(self.frames)


def test_pipeline_redacts_before_sink_and_releases_image() -> None:
    sink = StubSink()
    pipeline = CapturePipeline(
        StubExtractor(),
        sink,
        ExclusionEngine(blocked_apps={"keepass"}, blocked_domains={"bank.example"}),
    )
    window = ActiveWindow(
        hwnd=1,
        process_name="chrome.exe",
        app_name="chrome.exe",
        title="Docs",
        device_name="DISPLAY1",
        url="https://docs.example.test",
    )
    image = Image.new("RGB", (32, 32), "white")

    frame_id = pipeline.process(window, image)

    assert frame_id == 1
    assert "secret@example.test" not in sink.frames[0].text


def test_excluded_activity_does_not_reach_sink() -> None:
    sink = StubSink()
    pipeline = CapturePipeline(
        StubExtractor(),
        sink,
        ExclusionEngine(blocked_apps={"keepass"}, blocked_domains={"bank.example"}),
    )
    window = ActiveWindow(
        hwnd=1,
        process_name="KeePass.exe",
        app_name="KeePass.exe",
        title="Passwords",
        device_name="DISPLAY1",
    )

    assert pipeline.process(window, Image.new("RGB", (32, 32), "white")) is None
    assert sink.frames == []


def test_bounded_queue_drops_after_capacity() -> None:
    queue = BoundedCaptureQueue(maxsize=1)
    window = ActiveWindow(1, "code.exe", "Code.exe", "main.py", "DISPLAY1")
    first = CaptureJob(window, Image.new("RGB", (1, 1)))
    second = CaptureJob(window, Image.new("RGB", (1, 1)))

    assert queue.put(first) is True
    assert queue.put(second) is False
