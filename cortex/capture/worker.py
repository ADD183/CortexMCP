import logging

from cortex.capture.debounce import CaptureDebouncer
from cortex.capture.input import InputCounter
from cortex.capture.pipeline import CapturePipeline
from cortex.capture.screenshot import ActiveMonitorScreenshot
from cortex.capture.window import (
    enable_dpi_awareness,
    get_foreground_window,
    poll_foreground_changes,
)
from cortex.config import get_settings
from cortex.db.ingest import IngestWriter
from cortex.db.postgres import PostgresDatabase
from cortex.extract.ocr import TesseractExtractor
from cortex.extract.routing import ExtractionRouter
from cortex.extract.vision import OllamaVisionExtractor
from cortex.logging import configure_logging
from cortex.privacy.consent import ConsentStore
from cortex.privacy.exclusions import ExclusionEngine
from cortex.privacy.redaction_log import RedactionLogger


def main() -> int:
    configure_logging()
    logger = logging.getLogger(__name__)
    consent = ConsentStore(
        __import__("pathlib").Path.home() / ".cortexmcp" / "consent.json"
    )
    if not consent.is_granted():
        logger.info("capture not started because consent is not granted")
        return 1

    enable_dpi_awareness()
    counter = InputCounter()
    counter.start()
    debouncer = CaptureDebouncer(2.0)
    screenshot = ActiveMonitorScreenshot()
    settings = get_settings()
    ocr = TesseractExtractor(settings.tesseract_cmd)
    vision = OllamaVisionExtractor(settings.ollama_url, settings.ollama_vision_model)
    extractor = ExtractionRouter(ocr, vision)
    sink = IngestWriter(PostgresDatabase(settings.database_dsn))
    database = PostgresDatabase(settings.database_dsn)
    pipeline = CapturePipeline(
        extractor,
        sink,
        ExclusionEngine(),
        redaction_logger=RedactionLogger(database),
    )

    def on_window_change(_window: object) -> None:
        if debouncer.should_capture():
            try:
                active = get_foreground_window()
                image = screenshot.capture()
                if active:
                    pipeline.process(
                        active,
                        image,
                        counter.snapshot_and_reset(),
                    )
                else:
                    image.close()
            except (OSError, RuntimeError):
                logger.warning("capture attempt failed")

    poll_foreground_changes(on_window_change)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
