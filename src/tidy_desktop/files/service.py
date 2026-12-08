from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tidy_desktop.files.models import FileRecord
from tidy_desktop.files.schemas import File, FileCreate


class FileAlreadyExistsError(Exception):
    def __init__(self, path: str) -> None:
        super().__init__(f"A file with path {path!r} already exists")
        self.path = path


class FilesService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, data: FileCreate) -> File:
        record = FileRecord(**data.model_dump())
        self.session.add(record)
        try:
            self.session.commit()
        except IntegrityError as error:  # the UNIQUE constraint on path
            self.session.rollback()
            raise FileAlreadyExistsError(data.path) from error
        return File.model_validate(record)

    def list_all(self) -> list[File]:
        records = self.session.scalars(select(FileRecord).order_by(FileRecord.id))
        return [File.model_validate(record) for record in records]

    def get(self, file_id: int) -> File | None:
        record = self.session.get(FileRecord, file_id)
        return File.model_validate(record) if record else None
