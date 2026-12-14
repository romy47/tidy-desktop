"""Runs each engine's stage on each sample, and times and scores what it extracts."""

import dataclasses
import json
import time
from collections.abc import Mapping, Sequence
from datetime import datetime

from evals.extraction.metrics import (
    best_reference_similarity,
    character_error_rate,
    keyword_recall,
    photo_scores,
    rouge_l,
    word_error_rate,
    word_f1,
)
from evals.extraction.retrieval import build_queries, rank, retrieval_scores
from evals.extraction.types import (
    Embedder,
    EngineName,
    RetrievalScores,
    RunInfo,
    RunResults,
    Sample,
    SampleResult,
    Task,
)
from evals.extraction.usage_recorder import UsageRecorder
from tidy_desktop.processing_pipeline.core.types import Stage, StageContext
from tidy_desktop.processing_pipeline.core.utils.run_sync import run_sync
from tidy_desktop.processing_pipeline.stages.pdf_text_stage import PdfTextStage
from tidy_desktop.processing_queue.types import Job


class ExtractionBenchmark:
    """Runs the pipeline's own stages outside the queue, one sample at a time.

    Each (task, engine) pair has its own stage, e.g. (Task.OCR, EngineName.TESSERACT) is
    OcrStage(TesseractOcrEngine()). PDFs get PdfTextStage first, untimed, since ocr and
    image_caption need its result. A stage that raises becomes a result with an error.
    """

    def __init__(
        self,
        stages: Mapping[tuple[Task, EngineName], Stage],
        recorder: UsageRecorder,
        embedder: Embedder | None = None,
    ) -> None:
        self.stages = stages
        self.recorder = recorder  # observes every LLM client the stages use
        self.embedder = embedder  # adds embedding_similarity and the retrieval test when set

    def run(self, samples: Sequence[Sample], label: str) -> RunResults:
        """Every stage on every sample that needs its task, with the run's wall-clock time.

        With an embedder, each caption also gets embedding_similarity to its references, and
        each caption engine gets RetrievalScores.
        """
        started_at = datetime.now()
        start = time.perf_counter()
        results = [
            self.run_one(sample, task, engine)
            for sample in samples
            for task, engine in self.stages
            if task in sample.tasks
        ]
        wall_seconds = time.perf_counter() - start

        retrieval = self.caption_retrieval(samples, results) if self.embedder else {}
        info = RunInfo(
            label=label,
            started_at=started_at,
            wall_seconds=wall_seconds,
            engines=tuple(dict.fromkeys(engine for _, engine in self.stages)),
            tasks=tuple(dict.fromkeys(task for task, _ in self.stages)),
            sample_count=len(samples),
        )
        return RunResults(info=info, results=tuple(results), retrieval=retrieval)

    def run_one(self, sample: Sample, task: Task, engine: EngineName) -> SampleResult:
        """One stage on one sample: its output, latency, usage and scores."""
        context = _context_for(sample)
        if sample.file_type == "pdf" and task != Task.PDF_TEXT:
            PdfTextStage().run(context)
        self.recorder.take()  # start this result's usage from zero

        error = None
        start = time.perf_counter()
        try:
            self.stages[(task, engine)].run(context)
        except Exception as raised:
            error = f"{type(raised).__name__}: {raised}"
        latency_ms = (time.perf_counter() - start) * 1000
        usage = self.recorder.take()

        output = "" if error else output_of(task, context)
        scores = {} if error else score(task, sample, context)
        if not error and task == Task.CAPTION and self.embedder and sample.reference_captions:
            scores["embedding_similarity"] = self._embedding_similarity(output, sample)
        return SampleResult(
            sample_id=sample.id,
            dataset=sample.dataset,
            task=task,
            engine=engine,
            output=output,
            latency_ms=latency_ms,
            usage=usage,
            scores=scores,
            error=error,
            scan_of=sample.scan_of,
        )

    def caption_retrieval(
        self, samples: Sequence[Sample], results: Sequence[SampleResult]
    ) -> dict[EngineName, RetrievalScores]:
        """Search each engine's captions with build_queries(samples) and score the rankings."""
        assert self.embedder is not None
        queries = build_queries([s for s in samples if Task.CAPTION in s.tasks])
        if not queries:
            return {}
        query_vectors = self._embed([query.text for query in queries])

        scores = {}
        for engine in dict.fromkeys(e for t, e in self.stages if t == Task.CAPTION):
            captions = {
                r.sample_id: r.output
                for r in results
                if r.task == Task.CAPTION and r.engine == engine and r.output
            }
            if not captions:
                continue
            vectors = dict(zip(captions, self._embed(list(captions.values())), strict=True))
            rankings = [
                (rank(vector, vectors), query.relevant)
                for query, vector in zip(queries, query_vectors, strict=True)
            ]
            scores[engine] = retrieval_scores(rankings)
        return scores

    def _embedding_similarity(self, caption: str, sample: Sample) -> float:
        caption_vector, *reference_vectors = self._embed([caption, *sample.reference_captions])
        return best_reference_similarity(caption_vector, reference_vectors)

    def _embed(self, texts: list[str]) -> list[list[float]]:
        assert self.embedder is not None
        # TODO: await this once the benchmark runs on the async pipeline.
        return run_sync(self.embedder.embed(texts))


def output_of(task: Task, context: StageContext) -> str:
    """What the task's stage saved in context, as text. Empty when it saved nothing."""
    match task:
        case Task.PDF_TEXT:
            return context.pdf_text.text if context.pdf_text else ""
        case Task.OCR:
            return context.ocr_text.text if context.ocr_text else ""
        case Task.EXIF:
            metadata = context.photo_metadata
            return json.dumps(dataclasses.asdict(metadata), default=str) if metadata else ""
        case Task.CAPTION:
            return context.image_caption.text if context.image_caption else ""


def score(task: Task, sample: Sample, context: StageContext) -> dict[str, float]:
    """The metrics that apply: cer, wer and word_f1 for text, one per field for EXIF,
    keyword_recall and rouge_l against reference captions for captions. Nothing for a right
    answer the sample doesn't have."""
    output = output_of(task, context)
    if task in (Task.PDF_TEXT, Task.OCR):
        if sample.expected_text is None:
            return {}
        return {
            "cer": character_error_rate(sample.expected_text, output),
            "wer": word_error_rate(sample.expected_text, output),
            "word_f1": word_f1(sample.expected_text, output),
        }
    if task == Task.EXIF:
        if sample.expected_photo is None:
            return {}
        return photo_scores(sample.expected_photo, context.photo_metadata)
    scores = {}
    if sample.keywords:
        scores["keyword_recall"] = keyword_recall(output, sample.keywords)
    if sample.reference_captions:
        scores["rouge_l"] = rouge_l(output, sample.reference_captions)
    return scores


def _context_for(sample: Sample) -> StageContext:
    """A fresh context, as the worker would make for a claimed file."""
    job = Job(
        file_id=0,
        path=str(sample.path),
        folder=str(sample.path.parent),
        file_type=sample.file_type,
        attempts=1,
    )
    return StageContext(job=job, path=sample.path)
