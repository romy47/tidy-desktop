"""add watcher and queue fields to files

Revision ID: c039059e76a5
Revises: d79390103507
Create Date: 2026-12-12 15:11:26.018684

"""

from collections.abc import Sequence
from pathlib import PurePath

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c039059e76a5"
down_revision: str | Sequence[str] | None = "d79390103507"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # folder starts out nullable so existing rows can be filled in before it becomes required.
    with op.batch_alter_table("files", schema=None) as batch_op:
        batch_op.add_column(sa.Column("folder", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("file_type", sa.String(length=32), nullable=True))
        batch_op.add_column(
            sa.Column("status", sa.String(length=20), server_default="new", nullable=False)
        )
        batch_op.add_column(sa.Column("attempts", sa.Integer(), server_default="0", nullable=False))
        batch_op.add_column(sa.Column("last_error", sa.String(), nullable=True))
        batch_op.create_index(batch_op.f("ix_files_folder"), ["folder"], unique=False)
        batch_op.create_index(batch_op.f("ix_files_status"), ["status"], unique=False)

    # Rows added before the watcher existed: use the parent folder and the file's extension.
    files = sa.table(
        "files", sa.column("id"), sa.column("path"), sa.column("folder"), sa.column("file_type")
    )
    connection = op.get_bind()
    for row_id, path in connection.execute(sa.select(files.c.id, files.c.path)).all():
        suffix = PurePath(path).suffix
        connection.execute(
            files.update()
            .where(files.c.id == row_id)
            .values(folder=str(PurePath(path).parent), file_type=suffix[1:].lower() or None)
        )

    with op.batch_alter_table("files", schema=None) as batch_op:
        batch_op.alter_column("folder", existing_type=sa.String(), nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table("files", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_files_status"))
        batch_op.drop_index(batch_op.f("ix_files_folder"))
        batch_op.drop_column("last_error")
        batch_op.drop_column("attempts")
        batch_op.drop_column("status")
        batch_op.drop_column("file_type")
        batch_op.drop_column("folder")
