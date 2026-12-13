"""Types shared by the files feature: the model, the schemas, the service and the watcher."""

from enum import StrEnum


class FileStatus(StrEnum):
    """Where a file is on the conveyor belt, saved in files.status.

    new -> processing -> processed. A failed run goes back to new (after a backoff wait) until
    it runs out of attempts, then it ends as failed.
    """

    NEW = "new"  # waiting to be processed
    PROCESSING = "processing"  # claimed by a worker, see files.claimed_at
    PROCESSED = "processed"  # every processing pipeline stage succeeded
    FAILED = "failed"  # ran out of attempts, see files.last_error
    DUPLICATE = "duplicate"  # same content as a file we already have, so never processed twice


class SyncOutcome(StrEnum):
    """What FilesService.sync_file did with a file. Only returned and logged, never saved."""

    CREATED = "created"  # new path, new content: saved with status "new"
    DUPLICATE = "duplicate"  # new path, but the content is already stored under another path
    CHANGED = "changed"  # known path whose content changed: back to status "new"
    UNCHANGED = "unchanged"  # known path, same content: nothing to do
