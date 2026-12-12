import logging
import os
from collections import Counter
from pathlib import Path
from queue import Full, Queue
from threading import Thread
from uuid import UUID

import psycopg
from PIL import Image

from cortex.capture.debounce import CaptureDebouncer
from cortex.capture.gate import capture_if_allowed
from cortex.capture.input import InputCounter
from cortex.capture.pipeline import CapturePipeline
from cortex.capture.screenshot import ActiveMonitorScreenshot
from cortex.capture.window import (
    ActiveWindow,
    WinEventWatcher,
    enable_dpi_awareness,
    get_foreground_window,
)
from cortex.config import get_settings
from cortex.db.dashboard import record_discarded_activity
from cortex.db.ingest import IngestWriter
from cortex.db.postgres import PostgresDatabase
from cortex.extract.ocr import TesseractExtractor
from cortex.extract.routing import ExtractionRouter
from cortex.extract.vision import OllamaVisionExtractor
from cortex.logging import configure_logging
from cortex.models import InputCounts
from cortex.privacy.blocklist import Blocklist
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
    user_id = os.environ.get("CORTEX_ACTIVE_USER_ID") or None
    raw_session_id = os.environ.get("CORTEX_ACTIVE_SESSION_ID") or None
    if bool(user_id) != bool(raw_session_id):
        raise RuntimeError("Capture user and session IDs must be provided together")
    session_id = UUID(raw_session_id) if raw_session_id else None
    trigger_events: Queue[None] = Queue(maxsize=32)

    def request_capture() -> None:
        try:
            trigger_events.put_nowait(None)
        except Full:
            logger.debug("capture trigger queue full; coalescing event")

    counter = InputCounter(
        key_pause_seconds=settings.capture_keypause_seconds,
        on_key_pause=request_capture,
        on_click=request_capture,
        on_scroll=request_capture,
    )
    debouncer = CaptureDebouncer(settings.capture_interval_seconds)
    screenshot = ActiveMonitorScreenshot()
    ocr = TesseractExtractor(
        settings.tesseract_cmd,
        psm=settings.ocr_psm,
        preprocess_variant=settings.ocr_preprocess_variant,
        upscale_target_width=settings.ocr_upscale_target_width,
        upscale_factor=settings.ocr_upscale_factor,
        content_crop=settings.ocr_content_crop,
        crop_top_fraction=settings.ocr_crop_top_fraction,
        crop_bottom_fraction=settings.ocr_crop_bottom_fraction,
        layout_preserving=settings.ocr_layout_preserving,
        low_confidence_word_threshold=settings.ocr_low_confidence_word_threshold,
    )
    vision = OllamaVisionExtractor(settings.ollama_url, settings.ollama_vision_model)
    extractor = ExtractionRouter(
        ocr,
        vision,
        sparse_character_threshold=settings.ocr_sparse_character_threshold,
        sparse_text_density_threshold=settings.ocr_sparse_text_density_threshold,
        mean_confidence_threshold=settings.ocr_mean_confidence_threshold,
        low_confidence_word_ratio_threshold=(
            settings.ocr_low_confidence_word_ratio_threshold
        ),
    )
    database = PostgresDatabase(settings.database_dsn)
    sink = IngestWriter(database, user_id=user_id, session_id=session_id)
    blocklist = Blocklist(database)
    exclusions = ExclusionEngine(
        settings.blocked_apps,
        settings.blocked_domains,
        settings.blocked_domain_substrings,
        settings.blocked_title_keywords,
    )
    pipeline = CapturePipeline(
        extractor,
        sink,
        exclusions,
        redaction_logger=RedactionLogger(database),
    )
    jobs: Queue[tuple[ActiveWindow, Image.Image, InputCounts] | None] = Queue(
        maxsize=8
    )
    excluded_counts: Counter[str] = Counter()

    def process_jobs() -> None:
        while True:
            job = jobs.get()
            try:
                if job is None:
                    return
                window, image, input_counts = job
                blocklist_patterns = blocklist.refresh()
                pipeline.process(
                    window,
                    image,
                    input_counts,
                    blocklist_patterns,
                )
            except psycopg.Error as exc:
                image.close()
                logger.warning(
                    "capture skipped; privacy blocklist unavailable",
                    extra={"error": type(exc).__name__},
                )
            finally:
                jobs.task_done()

    processor = Thread(target=process_jobs, name="capture-processor", daemon=True)
    processor.start()

    def on_active_window(active: ActiveWindow) -> None:
        if not debouncer.should_capture():
            return
        if jobs.full():
            logger.warning("capture queue full; skipping screenshot")
            return
        image: Image.Image | None = None
        try:
            blocklist_patterns = blocklist.refresh()
            image, reason = capture_if_allowed(
                active,
                exclusions,
                screenshot.capture,
                blocklist_patterns,
            )
            if image is None:
                counter.snapshot_and_reset()
                excluded_reason = reason or "unknown"
                excluded_counts[excluded_reason] += 1
                try:
                    record_discarded_activity(
                        database,
                        user_id,
                        session_id,
                        reason,
                    )
                except psycopg.Error as exc:
                    logger.warning(
                        "could not record privacy exclusion",
                        extra={"error": type(exc).__name__},
                    )
                logger.info(
                    "capture skipped by privacy exclusion",
                    extra={
                        "reason": excluded_reason,
                        "count": excluded_counts[excluded_reason],
                    },
                )
                return
            snapshot = counter.snapshot_and_reset()
            input_counts = InputCounts(
                keys=snapshot.keys,
                clicks=snapshot.clicks,
                scrolls=snapshot.scrolls,
            )
            jobs.put_nowait((active, image, input_counts))
        except (Full, OSError, RuntimeError, ValueError, psycopg.Error) as exc:
            if image is not None:
                image.close()
            logger.warning(
                "capture attempt failed",
                extra={"error": type(exc).__name__},
            )

    watcher = WinEventWatcher(request_capture)
    try:
        counter.start()
        watcher.start()
        while True:
            trigger_events.get()
            active = get_foreground_window()
            if active is not None:
                on_active_window(active)
    finally:
        try:
            watcher.stop()
        finally:
            counter.stop()
            jobs.put(None)
            jobs.join()
            processor.join(timeout=15)
            if processor.is_alive():
                raise TimeoutError("Capture processor did not finish shutting down")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
