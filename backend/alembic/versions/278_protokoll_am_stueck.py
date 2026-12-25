"""Prüfprotokolle hängen auch am Stück: je Stück der bestehenden eine gewöhnliche Referenz, wo keine steht. Kein Datum
wird erraten.

Revision ID: 278
Revises: 277
"""

from alembic import op

revision = "278"
down_revision = "277"
branch_labels = None
depends_on = None

REFS = """
INSERT INTO document_refs (document_id, object_id, is_active, created_at, updated_at)
SELECT DISTINCT d.id, p.object_id, true, now(), now()
  FROM documents d
  JOIN document_refs f ON f.document_id = d.id AND f.field = 'order.protocol' AND f.is_active
  CROSS JOIN LATERAL jsonb_array_elements_text(coalesce(d.facts -> 'piece_ids', '[]'::jsonb)) AS e(id)
  JOIN pieces p ON p.id = e.id::bigint
 WHERE d.deleted_at IS NULL
   AND NOT EXISTS (SELECT 1 FROM document_refs r WHERE r.document_id = d.id AND r.object_id = p.object_id AND r.is_active)
"""


def upgrade() -> None:
    op.execute(REFS)


def downgrade() -> None:
    pass                                # die Referenzen stimmen auch ohne diese Fassung
