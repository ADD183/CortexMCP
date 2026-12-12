import re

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


class ImageCheckingSink(StubSink):
    def __init__(self, image: Image.Image) -> None:
        super().__init__()
        self.image = image

    def write_frame(self, frame: object) -> int:
        try:
            self.image.getpixel((0, 0))
        except ValueError:
            pass
        else:
            raise AssertionError("image must be released before database write")
        return super().write_frame(frame)


def test_pipeline_redacts_before_sink_and_releases_image() -> None:
    image = Image.new("RGB", (32, 32), "white")
    sink = ImageCheckingSink(image)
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
    frame_id = pipeline.process(window, image)

    assert frame_id == 1
    assert "secret@example.test" not in sink.frames[0].text
    assert sink.frames[0].extraction_method == "ocr"
    assert sink.frames[0].ocr_confidence == 0.9
    assert sink.frames[0].redactions_applied == 1


def test_pipeline_releases_image_when_extraction_fails() -> None:
    class FailingExtractor:
        def extract(self, _image: object) -> ExtractionResult:
            raise RuntimeError("synthetic extractor failure")

    image = Image.new("RGB", (32, 32), "white")
    pipeline = CapturePipeline(
        FailingExtractor(),
        StubSink(),
        ExclusionEngine(),
    )
    window = ActiveWindow(1, "code.exe", "Code.exe", "main.py", "DISPLAY1")

    assert pipeline.process(window, image) is None
    try:
        image.getpixel((0, 0))
    except ValueError:
        pass
    else:
        raise AssertionError("image must be released when extraction fails")


def test_pipeline_only_persists_confidence_for_ocr() -> None:
    class VisionExtractor:
        def extract(self, _image: object) -> ExtractionResult:
            return ExtractionResult(
                text="synthetic visual description",
                method="vision",
                confidence=0.8,
            )

    sink = StubSink()
    pipeline = CapturePipeline(VisionExtractor(), sink, ExclusionEngine())
    window = ActiveWindow(1, "code.exe", "Code.exe", "main.py", "DISPLAY1")

    pipeline.process(window, Image.new("RGB", (32, 32), "white"))

    assert sink.frames[0].extraction_method == "vision"
    assert sink.frames[0].ocr_confidence is None


def test_blocklisted_name_is_redacted_before_database_write() -> None:
    class ClientNameExtractor:
        def extract(self, _image: object) -> ExtractionResult:
            return ExtractionResult(
                text="Reviewed the Acme Labs integration",
                method="ocr",
                confidence=0.9,
            )

    class RecordingRedactionLogger:
        def __init__(self) -> None:
            self.counts = {}

        def log_counts(self, counts: dict[str, int]) -> None:
            self.counts = counts

    pattern = re.compile(r"(?<!\w)acme labs(?!\w)", re.IGNORECASE)
    logger = RecordingRedactionLogger()
    sink = StubSink()
    pipeline = CapturePipeline(
        ClientNameExtractor(),
        sink,
        ExclusionEngine(),
        redaction_logger=logger,
    )
    window = ActiveWindow(
        1,
        "code.exe",
        "Code.exe",
        "Acme Labs - Project",
        "DISPLAY1",
        "https://docs.example.test",
    )

    pipeline.process(
        window,
        Image.new("RGB", (32, 32), "white"),
        blocklist_patterns=(pattern,),
    )

    assert "Acme Labs" not in sink.frames[0].text
    assert "Acme Labs" not in sink.frames[0].window_title
    assert logger.counts == {"client_company": 2}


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
