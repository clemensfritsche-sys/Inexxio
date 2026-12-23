"""**Ein Link gehört zur Mail** (Änderungsakte U20, ``docs/history/konzept/senden-bauplan.md``).

* ``mail_links``: je Mail höchstens ein Link (``token`` eindeutig, ``message_id`` eindeutig). Die
  Dokumente der Mail sind ihre Parteien mit Rolle ``about`` – keine eigene Liste.
* **Das Papier eines Belegs trägt seine Partei selbst** (``documents.facts.party``): ausgestellt
  ist es mit der Freigabe, nicht mehr mit dem ersten Link. Nachgetragen aus dem ersten Link.
* Bestehende Links werden Links ihrer Mail, ihre Dokumente stehen an der Mail.
* ``document_links`` hat kein Mapping mehr; die Tabelle geht im nächsten Deploy
  (Zwei-Deploy-Regel, ``docs/backlog.md``).

Revision ID: 205
Revises: 204
"""

from alembic import op

revision = "205"
down_revision = "204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE mail_links (
            id BIGSERIAL PRIMARY KEY,
            token VARCHAR(64) NOT NULL UNIQUE,
            message_id BIGINT NOT NULL UNIQUE REFERENCES messages (id) ON DELETE CASCADE,
            created_at TIMESTAMPTZ NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL
        )""")
    op.execute("""
        UPDATE documents d SET facts = coalesce(d.facts, '{}'::jsonb)
                                       || jsonb_build_object('party', f.person_object_id)
          FROM (SELECT DISTINCT ON (document_id) document_id, person_object_id
                  FROM document_links ORDER BY document_id, id) f
         WHERE f.document_id = d.id AND f.person_object_id IS NOT NULL
           AND d.facts ? 'kind' AND NOT d.facts ? 'party'""")
    op.execute("""
        INSERT INTO mail_links (token, message_id, created_at, updated_at)
        SELECT DISTINCT ON (l.message_id) l.token, l.message_id, l.created_at, l.created_at
          FROM document_links l JOIN messages m ON m.id = l.message_id
         ORDER BY l.message_id, l.id""")
    op.execute("""
        INSERT INTO message_parties (message_id, object_id, role)
        SELECT DISTINCT l.message_id, d.object_id, 'about'
          FROM document_links l JOIN documents d ON d.id = l.document_id
          JOIN messages m ON m.id = l.message_id
         WHERE d.object_id IS NOT NULL AND NOT EXISTS (
               SELECT 1 FROM message_parties p WHERE p.message_id = l.message_id
                  AND p.object_id = d.object_id AND p.role = 'about')""")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS mail_links")
