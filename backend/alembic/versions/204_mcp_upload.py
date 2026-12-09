"""MCP: eine Datei hinein über einen Link (``services/mcp.receive``).

* ``ix_log_mcp_upload``: **eindeutig** je Einmal-Nummer des Links – ein Link zum Hochladen gilt
  genau einmal.

Revision ID: 204
Revises: 203
"""

from alembic import op

revision = "204"
down_revision = "203"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_log_mcp_upload ON log ((payload ->> 'nonce')) "
               "WHERE event = 'mcp.upload'")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_log_mcp_upload")
