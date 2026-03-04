"""billing subscriptions and pro mei entities

Revision ID: 0005_billing_pro_mei
Revises: 0004_ledger_bank_fields
Create Date: 2026-03-04 16:00:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0005_billing_pro_mei"
down_revision = "0004_ledger_bank_fields"
branch_labels = None
depends_on = None


plan_code_enum = sa.Enum("basic", "pro_mei", name="plancode")
subscription_status_enum = sa.Enum("active", "pending", "canceled", "past_due", name="subscriptionstatus")
counterparty_type_enum = sa.Enum("client", "supplier", "both", name="counterpartytype")

plan_code_existing = postgresql.ENUM("basic", "pro_mei", name="plancode", create_type=False)
subscription_status_existing = postgresql.ENUM("active", "pending", "canceled", "past_due", name="subscriptionstatus", create_type=False)
counterparty_type_existing = postgresql.ENUM("client", "supplier", "both", name="counterpartytype", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    plan_code_enum.create(bind, checkfirst=True)
    subscription_status_enum.create(bind, checkfirst=True)
    counterparty_type_enum.create(bind, checkfirst=True)

    op.create_table(
        "subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("plan_code", plan_code_existing, nullable=False),
        sa.Column("status", subscription_status_existing, nullable=False),
        sa.Column("mercadopago_subscription_id", sa.String(length=120), nullable=True),
        sa.Column("mercadopago_payer_id", sa.String(length=120), nullable=True),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("grace_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_event_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id"),
    )
    op.create_index(op.f("ix_subscriptions_tenant_id"), "subscriptions", ["tenant_id"], unique=True)
    op.create_index(op.f("ix_subscriptions_user_id"), "subscriptions", ["user_id"], unique=False)
    op.create_index(op.f("ix_subscriptions_status"), "subscriptions", ["status"], unique=False)
    op.create_index(op.f("ix_subscriptions_mercadopago_subscription_id"), "subscriptions", ["mercadopago_subscription_id"], unique=True)

    op.create_table(
        "subscription_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("subscription_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("external_event_id", sa.String(length=180), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reprocess_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("external_event_id"),
    )
    op.create_index(op.f("ix_subscription_events_tenant_id"), "subscription_events", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_subscription_events_subscription_id"), "subscription_events", ["subscription_id"], unique=False)
    op.create_index(op.f("ix_subscription_events_external_event_id"), "subscription_events", ["external_event_id"], unique=True)
    op.create_index(op.f("ix_subscription_events_status"), "subscription_events", ["status"], unique=False)

    op.create_table(
        "counterparties",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("type", counterparty_type_existing, nullable=False),
        sa.Column("document", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_counterparties_tenant_id"), "counterparties", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_counterparties_user_id"), "counterparties", ["user_id"], unique=False)

    op.create_table(
        "cost_centers",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_cost_centers_tenant_id"), "cost_centers", ["tenant_id"], unique=False)
    op.create_index(op.f("ix_cost_centers_user_id"), "cost_centers", ["user_id"], unique=False)

    op.add_column("transactions", sa.Column("counterparty_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("transactions", sa.Column("cost_center_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(None, "transactions", "counterparties", ["counterparty_id"], ["id"])
    op.create_foreign_key(None, "transactions", "cost_centers", ["cost_center_id"], ["id"])
    op.create_index(op.f("ix_transactions_counterparty_id"), "transactions", ["counterparty_id"], unique=False)
    op.create_index(op.f("ix_transactions_cost_center_id"), "transactions", ["cost_center_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_transactions_cost_center_id"), table_name="transactions")
    op.drop_index(op.f("ix_transactions_counterparty_id"), table_name="transactions")
    op.drop_constraint("transactions_cost_center_id_fkey", "transactions", type_="foreignkey")
    op.drop_constraint("transactions_counterparty_id_fkey", "transactions", type_="foreignkey")
    op.drop_column("transactions", "cost_center_id")
    op.drop_column("transactions", "counterparty_id")

    op.drop_index(op.f("ix_cost_centers_user_id"), table_name="cost_centers")
    op.drop_index(op.f("ix_cost_centers_tenant_id"), table_name="cost_centers")
    op.drop_table("cost_centers")

    op.drop_index(op.f("ix_counterparties_user_id"), table_name="counterparties")
    op.drop_index(op.f("ix_counterparties_tenant_id"), table_name="counterparties")
    op.drop_table("counterparties")

    op.drop_index(op.f("ix_subscription_events_status"), table_name="subscription_events")
    op.drop_index(op.f("ix_subscription_events_external_event_id"), table_name="subscription_events")
    op.drop_index(op.f("ix_subscription_events_subscription_id"), table_name="subscription_events")
    op.drop_index(op.f("ix_subscription_events_tenant_id"), table_name="subscription_events")
    op.drop_table("subscription_events")

    op.drop_index(op.f("ix_subscriptions_mercadopago_subscription_id"), table_name="subscriptions")
    op.drop_index(op.f("ix_subscriptions_status"), table_name="subscriptions")
    op.drop_index(op.f("ix_subscriptions_user_id"), table_name="subscriptions")
    op.drop_index(op.f("ix_subscriptions_tenant_id"), table_name="subscriptions")
    op.drop_table("subscriptions")

    counterparty_type_existing.drop(op.get_bind(), checkfirst=True)
    subscription_status_existing.drop(op.get_bind(), checkfirst=True)
    plan_code_existing.drop(op.get_bind(), checkfirst=True)
