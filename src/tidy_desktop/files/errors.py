"""Exceptions raised by the files feature."""


class FileAlreadyExistsError(Exception):
    """Another row already has this path (the UNIQUE constraint on files.path)."""

    def __init__(self, path: str) -> None:
        super().__init__(f"A file with path {path!r} already exists")
        self.path = path
