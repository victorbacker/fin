"""admin backoffice phase 6

Revision ID: 0006_admin_backoffice
Revises: 0005_billing_and_pro_mei
Create Date: 2026-03-04 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0006_admin_backoffice"
down_revision: str | None = "0005_billing_pro_mei"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    ticketstatus = sa.Enum("open", "pending", "resolved", "closed", name="ticketstatus")
    ticketstatus_existing = postgresql.ENUM(
        "open",
        "pending",
        "resolved",
        "closed",
        name="ticketstatus",
        create_type=False,
    )
    role_existing = postgresql.ENUM("user", "admin", "owner", name="role", create_type=False)
    ticketstatus.create(op.get_bind(), checkfirst=True)

    op.add_column("users", sa.Column("is_suspended", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("users", sa.Column("suspended_reason", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))
    op.alter_column("users", "is_suspended", server_default=None)

    op.create_table(
        "support_tickets",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("assigned_admin_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("status", ticketstatus_existing, nullable=False),
        sa.Column("subject", sa.String(length=180), nullable=False),
        sa.Column("latest_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assigned_admin_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_support_tickets_tenant_id", "support_tickets", ["tenant_id"], unique=False)
    op.create_index("ix_support_tickets_user_id", "support_tickets", ["user_id"], unique=False)
    op.create_index("ix_support_tickets_assigned_admin_id", "support_tickets", ["assigned_admin_id"], unique=False)
    op.create_index("ix_support_tickets_status", "support_tickets", ["status"], unique=False)

    op.create_table(
        "support_ticket_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("author_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("author_role", role_existing, nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("internal_only", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["ticket_id"], ["support_tickets.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_support_ticket_messages_tenant_id", "support_ticket_messages", ["tenant_id"], unique=False)
    op.create_index("ix_support_ticket_messages_ticket_id", "support_ticket_messages", ["ticket_id"], unique=False)
    op.create_index("ix_support_ticket_messages_author_user_id", "support_ticket_messages", ["author_user_id"], unique=False)

    op.create_table(
        "sensitive_access_grants",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("admin_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("target_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token", sa.String(length=120), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["admin_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["target_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token"),
    )
    op.create_index("ix_sensitive_access_grants_tenant_id", "sensitive_access_grants", ["tenant_id"], unique=False)
    op.create_index("ix_sensitive_access_grants_admin_user_id", "sensitive_access_grants", ["admin_user_id"], unique=False)
    op.create_index("ix_sensitive_access_grants_target_user_id", "sensitive_access_grants", ["target_user_id"], unique=False)
    op.create_index("ix_sensitive_access_grants_token", "sensitive_access_grants", ["token"], unique=True)
    op.create_index("ix_sensitive_access_grants_expires_at", "sensitive_access_grants", ["expires_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_sensitive_access_grants_expires_at", table_name="sensitive_access_grants")
    op.drop_index("ix_sensitive_access_grants_token", table_name="sensitive_access_grants")
    op.drop_index("ix_sensitive_access_grants_target_user_id", table_name="sensitive_access_grants")
    op.drop_index("ix_sensitive_access_grants_admin_user_id", table_name="sensitive_access_grants")
    op.drop_index("ix_sensitive_access_grants_tenant_id", table_name="sensitive_access_grants")
    op.drop_table("sensitive_access_grants")

    op.drop_index("ix_support_ticket_messages_author_user_id", table_name="support_ticket_messages")
    op.drop_index("ix_support_ticket_messages_ticket_id", table_name="support_ticket_messages")
    op.drop_index("ix_support_ticket_messages_tenant_id", table_name="support_ticket_messages")
    op.drop_table("support_ticket_messages")

    op.drop_index("ix_support_tickets_status", table_name="support_tickets")
    op.drop_index("ix_support_tickets_assigned_admin_id", table_name="support_tickets")
    op.drop_index("ix_support_tickets_user_id", table_name="support_tickets")
    op.drop_index("ix_support_tickets_tenant_id", table_name="support_tickets")
    op.drop_table("support_tickets")

    op.drop_column("users", "suspended_at")
    op.drop_column("users", "suspended_reason")
    op.drop_column("users", "is_suspended")

    ticketstatus = sa.Enum("open", "pending", "resolved", "closed", name="ticketstatus")
    ticketstatus.drop(op.get_bind(), checkfirst=True)
