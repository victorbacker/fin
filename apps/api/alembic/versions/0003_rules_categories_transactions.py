"""add rules categories and transactions

Revision ID: 0003_rules_categories_tx
Revises: 0002_imports_raw_tx
Create Date: 2026-03-04 12:10:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0003_rules_categories_tx"
down_revision = "0002_imports_raw_tx"
branch_labels = None
depends_on = None


category_type_enum = sa.Enum("in", "out", "both", name="categorytype")
transaction_source_enum = sa.Enum("import", "manual", name="transactionsource")
raw_type_existing = postgresql.ENUM("in", "out", name="rawtransactiontype", create_type=False)
category_type_existing = postgresql.ENUM("in", "out", "both", name="categorytype", create_type=False)
transaction_source_existing = postgresql.ENUM("import", "manual", name="transactionsource", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()

    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_enum e
                JOIN pg_type t ON t.oid = e.enumtypid
                WHERE t.typname = 'rawtransactionstatus'
                  AND e.enumlabel = 'SAVED'
            ) THEN
                ALTER TYPE rawtransactionstatus ADD VALUE 'SAVED';
            END IF;
        END;
        $$;
        """
    )

    category_type_enum.create(bind, checkfirst=True)
    transaction_source_enum.create(bind, checkfirst=True)

    op.create_table(
        "categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("type", category_type_existing, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_categories_tenant_id"), "categories", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_categories_user_id"), "categories", ["user_id"], unique=False)

    op.create_table(
        "rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("conditions_json", sa.Text(), nullable=False),
        sa.Column("action_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_rules_tenant_id"), "rules", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_rules_user_id"), "rules", ["user_id"], unique=False)

    op.add_column("raw_transactions", sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(None, "raw_transactions", "categories", ["category_id"], ["id"])
    op.create_index(op.f("ix_raw_transactions_category_id"), "raw_transactions", ["category_id"], unique=False)
    op.alter_column("raw_transactions", "import_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)

    op.create_table(
        "rule_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("rule_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("raw_transaction_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["raw_transaction_id"], ["raw_transactions.id"]),
        sa.ForeignKeyConstraint(["rule_id"], ["rules.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_rule_runs_tenant_id"), "rule_runs", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_rule_runs_user_id"), "rule_runs", ["user_id"], unique=False)
    op.create_index(op.f("ix_rule_runs_rule_id"), "rule_runs", ["rule_id"], unique=False)
    op.create_index(op.f("ix_rule_runs_raw_transaction_id"), "rule_runs", ["raw_transaction_id"], unique=False)

    op.create_table(
        "transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("description", sa.String(length=512), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("type", raw_type_existing, nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("account_id", sa.String(length=120), nullable=True),
        sa.Column("source", transaction_source_existing, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_transactions_tenant_id"), "transactions", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_transactions_user_id"), "transactions", ["user_id"], unique=False)
    op.create_index(op.f("ix_transactions_date"), "transactions", ["date"], unique=False)
    op.create_index(op.f("ix_transactions_type"), "transactions", ["type"], unique=False)
    op.create_index(op.f("ix_transactions_category_id"), "transactions", ["category_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_transactions_category_id"), table_name="transactions")
    op.drop_index(op.f("ix_transactions_type"), table_name="transactions")
    op.drop_index(op.f("ix_transactions_date"), table_name="transactions")
    op.drop_index(op.f("ix_transactions_user_id"), table_name="transactions")
    op.drop_index(op.f("ix_transactions_tenant_id"), table_name="transactions")
    op.drop_table("transactions")

    op.drop_index(op.f("ix_rule_runs_raw_transaction_id"), table_name="rule_runs")
    op.drop_index(op.f("ix_rule_runs_rule_id"), table_name="rule_runs")
    op.drop_index(op.f("ix_rule_runs_user_id"), table_name="rule_runs")
    op.drop_index(op.f("ix_rule_runs_tenant_id"), table_name="rule_runs")
    op.drop_table("rule_runs")

    op.alter_column("raw_transactions", "import_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)
    op.drop_index(op.f("ix_raw_transactions_category_id"), table_name="raw_transactions")
    op.drop_constraint("raw_transactions_category_id_fkey", "raw_transactions", type_="foreignkey")
    op.drop_column("raw_transactions", "category_id")

    op.drop_index(op.f("ix_rules_user_id"), table_name="rules")
    op.drop_index(op.f("ix_rules_tenant_id"), table_name="rules")
    op.drop_table("rules")

    op.drop_index(op.f("ix_categories_user_id"), table_name="categories")
    op.drop_index(op.f("ix_categories_tenant_id"), table_name="categories")
    op.drop_table("categories")

    transaction_source_existing.drop(op.get_bind(), checkfirst=True)
    category_type_existing.drop(op.get_bind(), checkfirst=True)