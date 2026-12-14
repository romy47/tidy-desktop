"""Types shared by the extraction eval: what it runs, on what, and what it measured."""

from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from evals.datasets.fake_downloads.types import DatasetName, ExpectedPhoto
from tidy_desktop.config import LLMProvider


class Task(StrEnum):
    """One kind of extraction, run by one pipeline stage."""

    PDF_TEXT = "pdf_text"  # PdfTextStage
    OCR = "ocr"  # OcrStage
    EXIF = "exif"  # ExifStage
    CAPTION = "caption"  # ImageCaptionStage


class EngineName(StrEnum):
    """Every engine the eval can compare, named as on the command line."""

    PYPDF = "pypdf"
    TESSERACT = "tesseract"
    PILLOW_EXIF = "pillow_exif"
    GEMMA4 = "gemma4"
    QWEN3_VL = "qwen3_vl"
    HAIKU = "haiku"


class EngineSpec(BaseModel):
    """What an engine can do, and the model behind it if it is an LLM."""

    model_config = ConfigDict(frozen=True)

    name: EngineName
    tasks: frozenset[Task]
    provider: LLMProvider | None = None  # None for engines that call no model
    model: str | None = None

    @property
    def is_paid(self) -> bool:
        """True when every call costs money, so it only runs when named on the command line."""
        return self.provider == "anthropic"


class Sample(BaseModel):
    """One file to extract from, with every right answer that is known for it."""

    model_config = ConfigDict(frozen=True)

    id: str  # unique in a run, e.g. "fake_downloads/Receipt-98696.pdf"
    dataset: DatasetName
    path: Path
    file_type: str  # extension without the dot, as in Job.file_type
    tasks: frozenset[Task]  # what to run on it
    category: str | None = None  # e.g. "receipt", for caption keyword checks
    expected_text: str | None = None
    expected_photo: ExpectedPhoto | None = None
    reference_captions: tuple[str, ...] = ()  # human-written descriptions
    keywords: tuple[str, ...] = ()  # words a good caption mentions, e.g. "receipt"
    scan_of: str | None = None  # id of the text PDF this sample is a scan of


class Usage(BaseModel):
    """What the model calls behind one result cost."""

    model_config = ConfigDict(frozen=True)

    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = 0.0  # None when a call's model has no price


class SampleResult(BaseModel):
    """One engine running one task on one sample."""

    model_config = ConfigDict(frozen=True)

    sample_id: str
    dataset: DatasetName
    task: Task
    engine: EngineName
    output: str  # the text, caption or EXIF the engine produced, as text
    latency_ms: float
    usage: Usage
    scores: dict[str, float]  # metric name to value, e.g. {"cer": 0.04, "wer": 0.1}
    error: str | None = None  # set instead of scores when the stage raised
    scan_of: str | None = None  # copied from the sample, to pair scans with their original


class RunInfo(BaseModel):
    """One run of the eval, so runs can be compared, e.g. before and after the async pipeline."""

    model_config = ConfigDict(frozen=True)

    label: str  # e.g. "sync-baseline"
    started_at: datetime
    wall_seconds: float  # from the first file to the last
    engines: tuple[EngineName, ...]
    tasks: tuple[Task, ...]
    sample_count: int


class CostEstimate(BaseModel):
    """What a run is expected to spend before it starts."""

    model_config = ConfigDict(frozen=True)

    by_engine: dict[EngineName, float]  # paid engine to USD
    total_usd: float


class RetrievalQuery(BaseModel):
    """A search someone might type, and the samples that should come up for it."""

    model_config = ConfigDict(frozen=True)

    text: str  # e.g. a human reference caption, or "boarding pass"
    relevant: frozenset[str]  # sample ids that count as a hit


class RetrievalScores(BaseModel):
    """How well one engine's captions let a search find the right files."""

    model_config = ConfigDict(frozen=True)

    queries: int
    recall_at_1: float  # share of queries with a relevant file ranked first
    recall_at_5: float  # share of queries with a relevant file in the top 5
    mrr: float  # mean of 1 / rank of the first relevant file


class RunResults(BaseModel):
    """Everything one run measured: saved as JSON, rendered as the markdown report."""

    model_config = ConfigDict(frozen=True)

    info: RunInfo
    results: tuple[SampleResult, ...]
    retrieval: dict[EngineName, RetrievalScores] = {}  # per caption engine, when embedded


class Embedder(Protocol):
    """Turns texts into vectors whose cosine similarity follows their meaning."""

    model: str

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """One vector per text, in the same order."""
        ...
