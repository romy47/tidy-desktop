"""Every engine the eval can run, and which of them run when none are named."""

from evals.extraction.types import EngineName, EngineSpec, Task

LLM_TASKS = frozenset({Task.OCR, Task.CAPTION})

ENGINES: dict[EngineName, EngineSpec] = {
    EngineName.PYPDF: EngineSpec(name=EngineName.PYPDF, tasks=frozenset({Task.PDF_TEXT})),
    EngineName.TESSERACT: EngineSpec(name=EngineName.TESSERACT, tasks=frozenset({Task.OCR})),
    EngineName.PILLOW_EXIF: EngineSpec(name=EngineName.PILLOW_EXIF, tasks=frozenset({Task.EXIF})),
    EngineName.GEMMA4: EngineSpec(
        name=EngineName.GEMMA4, tasks=LLM_TASKS, provider="ollama", model="gemma4:e4b"
    ),
    EngineName.QWEN3_VL: EngineSpec(
        name=EngineName.QWEN3_VL, tasks=LLM_TASKS, provider="ollama", model="qwen3-vl:8b-instruct"
    ),
    EngineName.HAIKU: EngineSpec(
        name=EngineName.HAIKU, tasks=LLM_TASKS, provider="anthropic", model="claude-haiku-5-5"
    ),
}

# Local embedding model for caption similarity and the retrieval test (ollama pull it once).
EMBEDDING_MODEL = "nomic-embed-text"

# Free engines only: paid ones run only when named with --engines.
DEFAULT_ENGINES = tuple(name for name, spec in ENGINES.items() if not spec.is_paid)
