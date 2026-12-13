from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from tidy_desktop.files.types import FileStatus

# A sha256 digest written as 64 lowercase hex characters.
Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class FileCreate(BaseModel):
    """The request body for POST /files. FastAPI returns 422 if it doesn't validate."""

    model_config = ConfigDict(extra="forbid")  # unknown fields are an error, not silently dropped

    path: str = Field(min_length=1, max_length=4096, examples=["/Users/me/Desktop/notes.txt"])
    hash: Sha256Hex = Field(description="sha256 of the file's contents, lowercase hex")
    size: int = Field(ge=0, description="Size in bytes")
    folder: str | None = Field(
        default=None, description="Watched folder the file is in; defaults to its parent folder"
    )


class File(BaseModel):
    """A stored file, as the API returns it."""

    model_config = ConfigDict(from_attributes=True)  # lets us build it from a FileRecord

    id: int
    path: str
    folder: str
    hash: str
    size: int
    file_type: str | None
    status: FileStatus
    attempts: int
    last_error: str | None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def assume_utc(cls, value: datetime) -> datetime:
        # SQLite stores no timezone, so datetimes come back "naive"; we always write UTC.
        return value if value.tzinfo else value.replace(tzinfo=UTC)
