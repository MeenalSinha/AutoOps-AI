"""Initial schema — incidents and knowledge tables with indexes.

Revision ID: 001_initial
Revises:
Create Date: 2025-01-01 00:00:00
"""
from typing import Union, Sequence
from alembic import op
import sqlalchemy as sa

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("incident_type", sa.String(50), nullable=False, server_default="unknown"),
        sa.Column("severity", sa.String(20), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(50), nullable=False, server_default="received"),
        sa.Column("reporter", sa.String(100), nullable=False, server_default="anonymous"),
        sa.Column("source", sa.String(50), nullable=False, server_default="api"),
        sa.Column("risk_score", sa.Float, nullable=True),
        sa.Column("github_issue_url", sa.String(500), nullable=True),
        sa.Column("jira_ticket_url", sa.String(500), nullable=True),
        sa.Column("resolution_summary", sa.Text, nullable=True),
        sa.Column("agent_logs_json", sa.Text, nullable=True),
        sa.Column("actions_taken_json", sa.Text, nullable=True),
        sa.Column("compliance_result_json", sa.Text, nullable=True),
        sa.Column("research_result_json", sa.Text, nullable=True),
        sa.Column("metadata_json", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_incidents_created_at", "incidents", ["created_at"])
    op.create_index("ix_incidents_severity",   "incidents", ["severity"])
    op.create_index("ix_incidents_status",     "incidents", ["status"])
    op.create_index("ix_incidents_incident_type", "incidents", ["incident_type"])
    op.create_index("ix_incidents_status_severity", "incidents", ["status", "severity"])

    op.create_table(
        "knowledge",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("tags_json", sa.Text, nullable=True),
        sa.Column("source", sa.String(100), nullable=False, server_default="internal"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("knowledge")
    op.drop_table("incidents")
