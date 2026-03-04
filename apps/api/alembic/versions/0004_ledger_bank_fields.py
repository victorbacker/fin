"""add bank fields to transactions

Revision ID: 0004_ledger_bank_fields
Revises: 0003_rules_categories_tx
Create Date: 2026-03-04 13:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "0004_ledger_bank_fields"
down_revision = "0003_rules_categories_tx"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("bank_name", sa.String(length=120), nullable=True))
    op.add_column("transactions", sa.Column("account_masked", sa.String(length=40), nullable=True))
    op.create_index(op.f("ix_transactions_bank_name"), "transactions", ["bank_name"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_transactions_bank_name"), table_name="transactions")
    op.drop_column("transactions", "account_masked")
    op.drop_column("transactions", "bank_name")
