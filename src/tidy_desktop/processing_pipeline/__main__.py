"""Run a worker: make work, or uv run python -m tidy_desktop.processing_pipeline"""

import contextlib
import logging
import signal
import threading
from datetime import timedelta

from pillow_heif import register_heif_opener

from tidy_desktop.config import get_settings
from tidy_desktop.db import SessionLocal
from tidy_desktop.llm.factory import get_llm_client
from tidy_desktop.processing_pipeline.core.runner import PipelineRunner
from tidy_desktop.processing_pipeline.core.worker import Worker
from tidy_desktop.processing_pipeline.engines.image_caption.llm_image_caption_engine import (
    LlmImageCaptionEngine,
)
from tidy_desktop.processing_pipeline.engines.ocr.tesseract_ocr_engine import TesseractOcrEngine
from tidy_desktop.processing_pipeline.stages.exif_stage import ExifStage
from tidy_desktop.processing_pipeline.stages.image_caption_stage import ImageCaptionStage
from tidy_desktop.processing_pipeline.stages.ocr_stage import OcrStage
from tidy_desktop.processing_pipeline.stages.pdf_text_stage import PdfTextStage
from tidy_desktop.processing_queue.sqlite_job_queue import SqliteJobQueue


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    register_heif_opener()
    settings = get_settings()
    queue = SqliteJobQueue(
        SessionLocal,
        max_attempts=settings.worker_max_attempts,
        visibility_timeout=timedelta(seconds=settings.worker_visibility_timeout_seconds),
        backoff_base=timedelta(seconds=settings.worker_backoff_base_seconds),
    )
    caption_client = get_llm_client(
        settings, provider=settings.image_caption_provider, model=settings.image_caption_model
    )
    stages = [
        PdfTextStage(),
        OcrStage(TesseractOcrEngine()),
        ExifStage(),
        ImageCaptionStage(
            LlmImageCaptionEngine(caption_client),
            pdf_pages=settings.image_caption_pdf_pages,
            pdf_max_pages=settings.image_caption_pdf_max_pages,
        ),
    ]
    worker = Worker(
        queue,
        PipelineRunner(stages),
        poll_interval=settings.worker_poll_interval_seconds,
        heartbeat_interval=settings.worker_heartbeat_seconds,
    )
    stop = threading.Event()
    # Ctrl+C raises KeyboardInterrupt; `kill` (SIGTERM) sets the event so the loop exits cleanly.
    signal.signal(signal.SIGTERM, lambda _signum, _frame: stop.set())
    with contextlib.suppress(KeyboardInterrupt):
        worker.run(stop)
    logging.info("stopped")


if __name__ == "__main__":
    main()
