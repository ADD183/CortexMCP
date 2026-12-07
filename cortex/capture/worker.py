import logging
from pathlib import Path
from queue import Full, Queue
from threading import Thread

from PIL import Image

from cortex.capture.debounce import CaptureDebouncer
from cortex.capture.input import InputCounter
from cortex.capture.pipeline import CapturePipeline
from cortex.capture.screenshot import ActiveMonitorScreenshot
from cortex.capture.window import (
    ActiveWindow,
    enable_dpi_awareness,
    poll_foreground,
)
from cortex.config import get_settings
from cortex.db.ingest import IngestWriter
from cortex.db.postgres import PostgresDatabase
from cortex.extract.ocr import TesseractExtractor
from cortex.extract.routing import ExtractionRouter
from cortex.extract.vision import OllamaVisionExtractor
from cortex.logging import configure_logging
from cortex.models import InputCounts
from cortex.privacy.consent import ConsentStore
from cortex.privacy.exclusions import ExclusionEngine
from cortex.privacy.redaction_log import RedactionLogger


def main() -> int:
    configure_logging()
    logger = logging.getLogger(__name__)
    consent = ConsentStore(Path.home() / ".cortexmcp" / "consent.json")
    if not consent.is_granted():
        logger.info("capture not started because consent is not granted")
        return 1

    enable_dpi_awareness()
    settings = get_settings()
    counter = InputCounter(key_pause_seconds=settings.capture_keypause_seconds)
    counter.start()
    debouncer = CaptureDebouncer(settings.capture_interval_seconds)
    screenshot = ActiveMonitorScreenshot()
    ocr = TesseractExtractor(settings.tesseract_cmd)
    vision = OllamaVisionExtractor(settings.ollama_url, settings.ollama_vision_model)
    extractor = ExtractionRouter(ocr, vision)
    sink = IngestWriter(PostgresDatabase(settings.database_dsn))
    database = PostgresDatabase(settings.database_dsn)
    exclusions = ExclusionEngine()
    pipeline = CapturePipeline(
        extractor,
        sink,
        exclusions,
        redaction_logger=RedactionLogger(database),
    )
    jobs: Queue[tuple[ActiveWindow, Image.Image, InputCounts]] = Queue(maxsize=8)

    def process_jobs() -> None:
        while True:
            window, image, input_counts = jobs.get()
            try:
                pipeline.process(window, image, input_counts)
            finally:
                jobs.task_done()

    Thread(target=process_jobs, name="capture-processor", daemon=True).start()

    def on_active_window(active: ActiveWindow) -> None:
        if exclusions.check(active.app_name, active.url).blocked:
            counter.snapshot_and_reset()
            return
        if not debouncer.should_capture():
            return
        if jobs.full():
            logger.warning("capture queue full; skipping screenshot")
            return
        image: Image.Image | None = None
        try:
            image = screenshot.capture()
            snapshot = counter.snapshot_and_reset()
            input_counts = InputCounts(
                keys=snapshot.keys,
                clicks=snapshot.clicks,
                scrolls=snapshot.scrolls,
            )
            jobs.put_nowait((active, image, input_counts))
        except (Full, OSError, RuntimeError):
            if image is not None:
                image.close()
            logger.warning("capture attempt failed")

    try:
        poll_foreground(on_active_window)
    finally:
        counter.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
