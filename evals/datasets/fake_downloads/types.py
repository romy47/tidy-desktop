"""The manifest: the right answer for every generated file."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class DatasetName(StrEnum):
    """Where a file in the fake Downloads folder comes from."""

    FAKE_DOWNLOADS = "fake_downloads"  # drawn by this generator, with exact text and EXIF
    CORD = "cord"  # real receipt photos with their text
    RVL_CDIP = "rvl_cdip"  # real scanned documents with their type
    SCREEN2WORDS = "screen2words"  # phone screenshots with written summaries
    COCO = "coco"  # everyday photos with written captions


class ExpectedLocation(BaseModel):
    """Where a fake photo says it was taken, in decimal degrees. South and west are negative."""

    model_config = ConfigDict(frozen=True)

    latitude: float
    longitude: float


class ExpectedPhoto(BaseModel):
    """The EXIF tags written into a fake photo."""

    model_config = ConfigDict(frozen=True)

    camera_make: str
    camera_model: str
    taken_at: datetime  # local time on the camera, with no time zone
    location: ExpectedLocation


class Expected(BaseModel):
    """What an extractor should find in a file. Only the parts that apply are set."""

    model_config = ConfigDict(frozen=True)

    text: str | None = None  # the visible text of a PDF, screenshot or paper photo
    photo: ExpectedPhoto | None = None  # the EXIF tags of a camera photo
    captions: tuple[str, ...] = ()  # human-written descriptions, from a public dataset


class ManifestEntry(BaseModel):
    """The right answer for one generated file or folder."""

    model_config = ConfigDict(frozen=True)

    path: str  # relative to the output folder; folders end with "/"
    category: str
    format: str
    dataset: DatasetName = DatasetName.FAKE_DOWNLOADS
    duplicate_of: str | None = None  # path of the original, when this is a copy
    scan_of: str | None = None  # path of the text PDF, when this is its image-only scan
    expected: Expected | None = None  # None when there is nothing to extract, e.g. an archive
