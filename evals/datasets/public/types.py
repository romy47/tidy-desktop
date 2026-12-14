"""Types for the public datasets make eval-data downloads."""

from pydantic import BaseModel, ConfigDict

from evals.datasets.fake_downloads.types import DatasetName


class HfDataset(BaseModel):
    """A public dataset on Hugging Face to take a small sample from."""

    model_config = ConfigDict(frozen=True)

    repo_id: str  # e.g. "naver-clova-ix/cord-v2"
    split: str
    license: str  # as its dataset card states it


class PublicSample(BaseModel):
    """One downloaded file and its right answers, a line of the cache's samples.jsonl."""

    model_config = ConfigDict(frozen=True)

    dataset: DatasetName
    file: str  # file name in the dataset's cache folder, e.g. "0007.jpg"
    category: str  # our category for it, e.g. "receipt", "photo" or "screenshot"
    text: str | None = None  # the full text, where the dataset has it (CORD)
    captions: tuple[str, ...] = ()  # human-written descriptions (Screen2Words, COCO)
