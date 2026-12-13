"""Types shared by the files feature: the model, the schemas, the service and the watcher."""

from enum import StrEnum


class FileStatus(StrEnum):
    """Where a file is on the conveyor belt, saved in files.status. The queue adds more later."""

    NEW = "new"  # waiting to be processed
    DUPLICATE = "duplicate"  # same content as a file we already have, so never processed twice


class SyncOutcome(StrEnum):
    """What FilesService.sync_file did with a file. Only returned and logged, never saved."""

    CREATED = "created"  # new path, new content: saved with status "new"
    DUPLICATE = "duplicate"  # new path, but the content is already stored under another path
    CHANGED = "changed"  # known path whose content changed: back to status "new"
    UNCHANGED = "unchanged"  # known path, same content: nothing to do
