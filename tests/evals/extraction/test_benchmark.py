from pathlib import Path
from uuid import uuid4

import pytest

from evals.datasets.fake_downloads.types import DatasetName
from evals.extraction.benchmark import ExtractionBenchmark, output_of, score
from evals.extraction.types import Embedder, EngineName, Sample, Task
from evals.extraction.usage_recorder import UsageRecorder
from tidy_desktop.llm.clients.types import LLMResponse
from tidy_desktop.processing_pipeline.core.types import (
    ExtractedText,
    ImageCaption,
    Stage,
    StageContext,
    TextSource,
)
from tidy_desktop.processing_queue.types import Job


class FakeOcrStage(Stage):
    """Reads fixed text, and reports one model call to the recorder."""

    name = "ocr"

    def __init__(self, text: str, recorder: UsageRecorder | None = None) -> None:
        self.text = text
        self.recorder = recorder

    def run(self, context: StageContext) -> None:
        if self.recorder is not None:
            self.recorder.on_complete(uuid4(), [], None, llm_response())
        context.ocr_text = ExtractedText(
            text=self.text, page_count=1, source=TextSource.VISION_MODEL
        )


class FakeCaptionStage(Stage):
    name = "image_caption"

    def run(self, context: StageContext) -> None:
        context.image_caption = ImageCaption(
            text="A boarding pass for a flight", model="fake", page_count=1
        )


class BrokenStage(Stage):
    name = "ocr"

    def run(self, context: StageContext) -> None:
        raise OSError("cannot read image")


class FakeEmbedder(Embedder):
    """Embeds each text as counts of a few words, so equal texts get equal vectors."""

    model = "fake-embed"
    WORDS = ("boarding", "pass", "flight", "receipt", "dog")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[float(text.lower().split().count(w)) for w in self.WORDS] for text in texts]


def llm_response() -> LLMResponse:
    return LLMResponse(
        text="",
        provider="fake",
        model="fake-1",
        input_tokens=1000,
        output_tokens=50,
        cost_usd=0.002,
        latency_ms=0.0,
        stop_reason="stop",
        started_at=0.0,
        finished_at=0.0,
    )


def screenshot(tmp_path: Path, n: int = 1) -> Sample:
    return Sample(
        id=f"fake_downloads/shot-{n}.png",
        dataset=DatasetName.FAKE_DOWNLOADS,
        path=tmp_path / f"shot-{n}.png",
        file_type="png",
        tasks=frozenset({Task.OCR, Task.CAPTION}),
        category="boarding_pass",
        expected_text="Boarding pass Gate 12",
        keywords=("boarding pass",),
        reference_captions=("a boarding pass for a flight",),
    )


def context_for(sample: Sample) -> StageContext:
    job = Job(file_id=1, path=str(sample.path), folder="", file_type=sample.file_type, attempts=1)
    return StageContext(job=job, path=sample.path)


def test_runs_every_stage_whose_task_the_sample_needs(tmp_path: Path) -> None:
    benchmark = ExtractionBenchmark(
        {
            (Task.OCR, EngineName.TESSERACT): FakeOcrStage("Boarding pass Gate 12"),
            (Task.OCR, EngineName.GEMMA4): FakeOcrStage("Boarding pass Gate 21"),
            (Task.CAPTION, EngineName.GEMMA4): FakeCaptionStage(),
            (Task.EXIF, EngineName.PILLOW_EXIF): BrokenStage(),
        },
        UsageRecorder(),
    )
    run = benchmark.run([screenshot(tmp_path)], label="test")
    assert {(r.task, r.engine) for r in run.results} == {
        (Task.OCR, EngineName.TESSERACT),
        (Task.OCR, EngineName.GEMMA4),
        (Task.CAPTION, EngineName.GEMMA4),
    }


def test_scores_each_result_against_the_sample(tmp_path: Path) -> None:
    benchmark = ExtractionBenchmark(
        {(Task.OCR, EngineName.TESSERACT): FakeOcrStage("Boarding pass Gate 12")}, UsageRecorder()
    )
    [result] = benchmark.run([screenshot(tmp_path)], label="test").results
    assert result.output == "Boarding pass Gate 12"
    assert result.scores["cer"] == 0.0
    assert result.scores["word_f1"] == 1.0
    assert result.latency_ms >= 0.0
    assert result.error is None


def test_each_result_gets_only_its_own_model_usage(tmp_path: Path) -> None:
    recorder = UsageRecorder()
    benchmark = ExtractionBenchmark(
        {(Task.OCR, EngineName.HAIKU): FakeOcrStage("Boarding pass", recorder)}, recorder
    )
    run = benchmark.run([screenshot(tmp_path, 1), screenshot(tmp_path, 2)], label="test")
    for result in run.results:
        assert result.usage.calls == 1
        assert result.usage.input_tokens == 1000
        assert result.usage.cost_usd == pytest.approx(0.002)


def test_a_failing_stage_becomes_an_error_and_the_run_goes_on(tmp_path: Path) -> None:
    benchmark = ExtractionBenchmark(
        {
            (Task.OCR, EngineName.TESSERACT): BrokenStage(),
            (Task.CAPTION, EngineName.GEMMA4): FakeCaptionStage(),
        },
        UsageRecorder(),
    )
    results = {r.task: r for r in benchmark.run([screenshot(tmp_path)], label="test").results}
    assert results[Task.OCR].error == "OSError: cannot read image"
    assert results[Task.OCR].scores == {}
    assert results[Task.CAPTION].error is None


def test_run_info_describes_the_run(tmp_path: Path) -> None:
    benchmark = ExtractionBenchmark(
        {(Task.OCR, EngineName.TESSERACT): FakeOcrStage("x")}, UsageRecorder()
    )
    run = benchmark.run([screenshot(tmp_path, 1), screenshot(tmp_path, 2)], label="sync-baseline")
    assert run.info.label == "sync-baseline"
    assert run.info.sample_count == 2
    assert run.info.engines == (EngineName.TESSERACT,)
    assert run.info.tasks == (Task.OCR,)
    assert run.info.wall_seconds >= 0.0


def test_results_carry_the_scan_they_were_read_from(tmp_path: Path) -> None:
    scan = screenshot(tmp_path).model_copy(update={"scan_of": "fake_downloads/a.pdf"})
    benchmark = ExtractionBenchmark(
        {(Task.OCR, EngineName.TESSERACT): FakeOcrStage("x")}, UsageRecorder()
    )
    [result] = benchmark.run([scan], label="test").results
    assert result.scan_of == "fake_downloads/a.pdf"


def test_output_of_is_empty_when_the_stage_saved_nothing(tmp_path: Path) -> None:
    context = context_for(screenshot(tmp_path))
    assert output_of(Task.OCR, context) == ""
    assert output_of(Task.CAPTION, context) == ""


def test_caption_scores_use_keywords_and_reference_captions(tmp_path: Path) -> None:
    sample = screenshot(tmp_path)
    context = context_for(sample)
    FakeCaptionStage().run(context)
    scores = score(Task.CAPTION, sample, context)
    assert scores["keyword_recall"] == 1.0
    assert scores["rouge_l"] == 1.0


def test_caption_without_references_gets_no_rouge_l(tmp_path: Path) -> None:
    sample = screenshot(tmp_path).model_copy(update={"reference_captions": ()})
    context = context_for(sample)
    FakeCaptionStage().run(context)
    assert "rouge_l" not in score(Task.CAPTION, sample, context)


def test_text_without_an_expected_text_gets_no_scores(tmp_path: Path) -> None:
    sample = screenshot(tmp_path).model_copy(update={"expected_text": None})
    context = context_for(sample)
    FakeOcrStage("anything").run(context)
    assert score(Task.OCR, sample, context) == {}


def test_with_an_embedder_captions_get_embedding_similarity(tmp_path: Path) -> None:
    benchmark = ExtractionBenchmark(
        {(Task.CAPTION, EngineName.GEMMA4): FakeCaptionStage()}, UsageRecorder(), FakeEmbedder()
    )
    [result] = benchmark.run([screenshot(tmp_path)], label="test").results
    assert result.scores["embedding_similarity"] == pytest.approx(1.0)


def test_with_an_embedder_each_caption_engine_gets_retrieval_scores(tmp_path: Path) -> None:
    benchmark = ExtractionBenchmark(
        {
            (Task.OCR, EngineName.TESSERACT): FakeOcrStage("x"),
            (Task.CAPTION, EngineName.GEMMA4): FakeCaptionStage(),
        },
        UsageRecorder(),
        FakeEmbedder(),
    )
    run = benchmark.run([screenshot(tmp_path)], label="test")
    assert set(run.retrieval) == {EngineName.GEMMA4}
    assert run.retrieval[EngineName.GEMMA4].recall_at_1 == 1.0


def test_without_an_embedder_there_is_no_retrieval_test(tmp_path: Path) -> None:
    benchmark = ExtractionBenchmark(
        {(Task.CAPTION, EngineName.GEMMA4): FakeCaptionStage()}, UsageRecorder()
    )
    run = benchmark.run([screenshot(tmp_path)], label="test")
    assert run.retrieval == {}
    assert "embedding_similarity" not in run.results[0].scores
