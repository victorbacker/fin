"""add statement imports and raw transactions

Revision ID: 0002_imports_raw_tx
Revises: 0001_initial
Create Date: 2026-03-04 00:30:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0002_imports_raw_tx"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


import_status_enum = sa.Enum("PROCESSING", "DONE", "FAILED", name="statementimportstatus")
raw_type_enum = sa.Enum("in", "out", name="rawtransactiontype")
raw_status_enum = sa.Enum("PENDING", "CLASSIFIED", name="rawtransactionstatus")

import_status_existing = postgresql.ENUM("PROCESSING", "DONE", "FAILED", name="statementimportstatus", create_type=False)
raw_type_existing = postgresql.ENUM("in", "out", name="rawtransactiontype", create_type=False)
raw_status_existing = postgresql.ENUM("PENDING", "CLASSIFIED", name="rawtransactionstatus", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    import_status_enum.create(bind, checkfirst=True)
    raw_type_enum.create(bind, checkfirst=True)
    raw_status_enum.create(bind, checkfirst=True)

    op.create_table(
        "statement_imports",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", import_status_existing, nullable=False),
        sa.Column("bank_name", sa.String(length=120), nullable=True),
        sa.Column("account_masked", sa.String(length=40), nullable=True),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("s3_key", sa.String(length=512), nullable=False),
        sa.Column("file_hash", sa.String(length=128), nullable=False),
        sa.Column("logs", sa.Text(), nullable=False),
        sa.Column("method", sa.String(length=20), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_statement_imports_tenant_id"), "statement_imports", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_statement_imports_user_id"), "statement_imports", ["user_id"], unique=False)
    op.create_index(op.f("ix_statement_imports_status"), "statement_imports", ["status"], unique=False)
    op.create_index(op.f("ix_statement_imports_file_hash"), "statement_imports", ["file_hash"], unique=False)

    op.create_table(
        "raw_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("import_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("description", sa.String(length=512), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("type", raw_type_existing, nullable=False),
        sa.Column("account_id", sa.String(length=120), nullable=True),
        sa.Column("bank_name", sa.String(length=120), nullable=True),
        sa.Column("account_masked", sa.String(length=40), nullable=True),
        sa.Column("normalized_description", sa.String(length=512), nullable=False),
        sa.Column("dedup_key", sa.String(length=128), nullable=False),
        sa.Column("status", raw_status_existing, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["import_id"], ["statement_imports.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "dedup_key", name="uq_raw_transactions_tenant_dedup_key"),
    )
    op.create_index(op.f("ix_raw_transactions_tenant_id"), "raw_transactions", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_raw_transactions_user_id"), "raw_transactions", ["user_id"], unique=False)
    op.create_index(op.f("ix_raw_transactions_import_id"), "raw_transactions", ["import_id"], unique=False)
    op.create_index(op.f("ix_raw_transactions_date"), "raw_transactions", ["date"], unique=False)
    op.create_index(op.f("ix_raw_transactions_type"), "raw_transactions", ["type"], unique=False)
    op.create_index(op.f("ix_raw_transactions_dedup_key"), "raw_transactions", ["dedup_key"], unique=False)
    op.create_index(op.f("ix_raw_transactions_status"), "raw_transactions", ["status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_raw_transactions_status"), table_name="raw_transactions")
    op.drop_index(op.f("ix_raw_transactions_dedup_key"), table_name="raw_transactions")
    op.drop_index(op.f("ix_raw_transactions_type"), table_name="raw_transactions")
    op.drop_index(op.f("ix_raw_transactions_date"), table_name="raw_transactions")
    op.drop_index(op.f("ix_raw_transactions_import_id"), table_name="raw_transactions")
    op.drop_index(op.f("ix_raw_transactions_user_id"), table_name="raw_transactions")
    op.drop_index(op.f("ix_raw_transactions_tenant_id"), table_name="raw_transactions")
    op.drop_table("raw_transactions")

    op.drop_index(op.f("ix_statement_imports_file_hash"), table_name="statement_imports")
    op.drop_index(op.f("ix_statement_imports_status"), table_name="statement_imports")
    op.drop_index(op.f("ix_statement_imports_user_id"), table_name="statement_imports")
    op.drop_index(op.f("ix_statement_imports_tenant_id"), table_name="statement_imports")
    op.drop_table("statement_imports")

    import_status_enum.drop(op.get_bind(), checkfirst=True)
    raw_type_enum.drop(op.get_bind(), checkfirst=True)
    raw_status_enum.drop(op.get_bind(), checkfirst=True)
