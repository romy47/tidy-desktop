"""make eval-extraction: uv run python -m evals.extraction [--engines tesseract,gemma4] ...

Only free engines run unless paid ones are named, and never past --max-cost.
"""

import argparse
import logging
import sys
from collections import defaultdict
from collections.abc import Sequence
from itertools import zip_longest
from pathlib import Path

from ollama import AsyncClient

from evals.extraction.benchmark import ExtractionBenchmark
from evals.extraction.cost_guard import CostGuard
from evals.extraction.engines import DEFAULT_ENGINES, EMBEDDING_MODEL, ENGINES
from evals.extraction.errors import CostLimitError
from evals.extraction.ollama_embedder import OllamaEmbedder
from evals.extraction.report import render_report, save_run
from evals.extraction.samples import load_samples
from evals.extraction.types import EngineName, EngineSpec, Sample, Task
from evals.extraction.usage_recorder import UsageRecorder
from tidy_desktop.config import Settings, get_settings
from tidy_desktop.llm.clients.observed_client import ObservedLLMClient
from tidy_desktop.llm.factory import get_llm_client
from tidy_desktop.processing_pipeline.core.types import Stage
from tidy_desktop.processing_pipeline.engines.image_caption.llm_image_caption_engine import (
    LlmImageCaptionEngine,
)
from tidy_desktop.processing_pipeline.engines.ocr.tesseract_ocr_engine import TesseractOcrEngine
from tidy_desktop.processing_pipeline.engines.ocr.vision_ocr_engine import VisionOcrEngine
from tidy_desktop.processing_pipeline.stages.exif_stage import ExifStage
from tidy_desktop.processing_pipeline.stages.image_caption_stage import ImageCaptionStage
from tidy_desktop.processing_pipeline.stages.ocr_stage import OcrStage
from tidy_desktop.processing_pipeline.stages.pdf_text_stage import PdfTextStage

RESULTS_DIR = Path("evals/extraction/results")


def build_parser() -> argparse.ArgumentParser:
    """Every option, with defaults that cost nothing."""
    parser = argparse.ArgumentParser(description="Score text, EXIF and caption extraction.")
    parser.add_argument(
        "--engines",
        type=parse_engines,
        default=DEFAULT_ENGINES,
        help="comma-separated; paid ones (haiku) only run when listed here",
    )
    parser.add_argument("--label", default="local", help="names the run, e.g. sync-baseline")
    parser.add_argument("--max-files", type=int, default=50, help="per dataset")
    parser.add_argument("--max-cost", type=float, default=0.50, help="USD for paid calls")
    parser.add_argument(
        "--timeout", type=float, default=300.0, help="seconds per model call; local OCR is slow"
    )
    parser.add_argument(
        "--no-embeddings",
        action="store_true",
        help="skip embedding similarity and the retrieval test (no Ollama embedding model)",
    )
    parser.add_argument("--fake-downloads", type=Path, default=Path("fake_downloads"))
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    return parser


def parse_engines(text: str) -> tuple[EngineName, ...]:
    """ "tesseract, gemma4" as engine names, in order and without repeats.

    Raises argparse.ArgumentTypeError naming the valid engines when one is unknown.
    """
    names = [part.strip() for part in text.split(",") if part.strip()]
    valid = [engine.value for engine in EngineName]
    unknown = [name for name in names if name not in valid]
    if unknown:
        raise argparse.ArgumentTypeError(
            f"unknown engine {', '.join(unknown)}; choose from {', '.join(valid)}"
        )
    return tuple(dict.fromkeys(EngineName(name) for name in names))


def select_samples(samples: Sequence[Sample], max_files: int) -> list[Sample]:
    """At most max_files per dataset, keeping every scan with its original.

    Files are taken in turn from each mix of tasks, with scan pairs as a mix of their own,
    so photos are not crowded out by documents.
    """
    by_id = {sample.id: sample for sample in samples}
    scanned = {sample.scan_of for sample in samples if sample.scan_of in by_id}
    by_dataset: dict[str, list[Sample]] = defaultdict(list)
    for sample in samples:
        by_dataset[sample.dataset].append(sample)

    selected: list[Sample] = []
    for dataset_samples in by_dataset.values():
        groups: dict[frozenset[Task] | None, list[list[Sample]]] = defaultdict(list)
        for sample in dataset_samples:
            if sample.scan_of in by_id:
                groups[None].append([by_id[sample.scan_of], sample])
            elif sample.id not in scanned:
                groups[sample.tasks].append([sample])

        chosen: set[str] = set()
        for round_ in zip_longest(*groups.values()):
            for unit in round_:
                if unit is not None and len(chosen) + len(unit) <= max_files:
                    chosen.update(sample.id for sample in unit)
        selected += [sample for sample in dataset_samples if sample.id in chosen]
    return selected


def build_stages(
    engines: Sequence[EngineSpec], settings: Settings, recorder: UsageRecorder
) -> dict[tuple[Task, EngineName], Stage]:
    """The pipeline stage each engine runs for each of its tasks."""
    stages: dict[tuple[Task, EngineName], Stage] = {}
    for engine in engines:
        if engine.name == EngineName.PYPDF:
            stages[(Task.PDF_TEXT, engine.name)] = PdfTextStage()
        elif engine.name == EngineName.TESSERACT:
            stages[(Task.OCR, engine.name)] = OcrStage(TesseractOcrEngine())
        elif engine.name == EngineName.PILLOW_EXIF:
            stages[(Task.EXIF, engine.name)] = ExifStage()
        else:
            client = ObservedLLMClient(
                get_llm_client(settings, provider=engine.provider, model=engine.model),
                observers=[recorder],
            )
            stages[(Task.OCR, engine.name)] = OcrStage(VisionOcrEngine(client))
            stages[(Task.CAPTION, engine.name)] = ImageCaptionStage(LlmImageCaptionEngine(client))
    return stages


def main() -> None:
    """Load samples, estimate and check the cost, run, save the results and print the report."""
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    args = build_parser().parse_args()
    settings = get_settings().model_copy(update={"llm_timeout_seconds": args.timeout})

    manifest = args.fake_downloads.with_name(f"{args.fake_downloads.name}.manifest.json")
    if not manifest.exists():
        sys.exit(f"{manifest} not found: run make fake-files first")
    samples = select_samples(load_samples(args.fake_downloads, manifest), args.max_files)

    engines = [ENGINES[name] for name in args.engines]
    guard = CostGuard(args.max_cost)
    estimate = guard.estimate(engines, samples)
    print(f"{len(samples)} files, estimated cost ${estimate.total_usd:.2f}")
    try:
        guard.check(estimate)
    except CostLimitError as error:
        sys.exit(f"not running: {error}. Raise --max-cost or use fewer files or engines.")

    recorder = UsageRecorder()
    embedder = None
    if not args.no_embeddings:
        ollama = AsyncClient(host=settings.ollama_host, timeout=args.timeout)
        embedder = OllamaEmbedder(ollama, EMBEDDING_MODEL)
    benchmark = ExtractionBenchmark(build_stages(engines, settings, recorder), recorder, embedder)
    run = benchmark.run(samples, args.label)

    json_path, markdown_path = save_run(run, args.out)
    print(render_report(run))
    print(f"saved {markdown_path} and {json_path}")


if __name__ == "__main__":
    main()
