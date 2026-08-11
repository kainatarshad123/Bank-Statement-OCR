"""Create the statements table.

Revision ID: 0001_create_statements
Revises:
Create Date: 2026-08-03
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0001_create_statements"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the initial statements table."""

    connection = op.get_bind()
    inspector = sa.inspect(connection)

    if "statements" in inspector.get_table_names():
        return

    op.create_table(
        "statements",
        sa.Column(
            "statement_id",
            sa.String(length=36),
            nullable=False,
        ),
        sa.Column(
            "original_filename",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "stored_filename",
            sa.String(length=255),
            nullable=False,
        ),
        sa.Column(
            "content_type",
            sa.String(length=100),
            nullable=False,
        ),
        sa.Column(
            "file_size_bytes",
            sa.BigInteger(),
            nullable=False,
        ),
        sa.Column(
            "sha256",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=40),
            nullable=False,
        ),
        sa.Column(
            "processing_status",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "extraction_route",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "transaction_count",
            sa.Integer(),
            nullable=True,
        ),
        sa.Column(
            "reconciliation_status",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "warnings_json",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "error_code",
            sa.String(length=100),
            nullable=True,
        ),
        sa.Column(
            "result_json",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "uploaded_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("statement_id"),
        sa.UniqueConstraint("stored_filename"),
    )

    op.create_index(
        "ix_statements_sha256",
        "statements",
        ["sha256"],
        unique=False,
    )

    op.create_index(
        "ix_statements_status",
        "statements",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    """Remove the statements table."""

    connection = op.get_bind()
    inspector = sa.inspect(connection)

    if "statements" not in inspector.get_table_names():
        return

    op.drop_index(
        "ix_statements_status",
        table_name="statements",
    )

    op.drop_index(
        "ix_statements_sha256",
        table_name="statements",
    )

    op.drop_table("statements")