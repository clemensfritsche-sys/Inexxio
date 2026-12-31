"""Rückruf (Inhaber 31.12.2026, U137): wer etwas Gesperrtes draussen hat, wird informiert.

* ``recall_notes`` – «Kunde informiert»: zu welcher Sperre (die Marke am Stück, oder Artikel und Fassung), welcher Kunde, was er
  davon hatte, wie, freiwillig eine Notiz. Zurücknehmen ist eine neue Zeile (``undoes_id``). append-only.
* ``piece_marks.with_id`` – die Marke, mit der zusammen gesperrt wurde: Dose und abgeteilte Teile sind EINE Sperre. Leer = für
  sich allein; bestehende Zeilen ändern sich nicht.

Revision ID: 301
Revises: 300
"""

from alembic import op

revision = "301"
down_revision = "300"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE piece_marks ADD COLUMN IF NOT EXISTS with_id bigint REFERENCES piece_marks(id) ON DELETE RESTRICT;
CREATE TABLE IF NOT EXISTS recall_notes (
    id bigserial PRIMARY KEY,
    mark_id bigint REFERENCES piece_marks(id) ON DELETE RESTRICT,
    article_object_id bigint,
    version_n integer,
    customer_object_id bigint NOT NULL,
    things bigint[] NOT NULL,
    how varchar(10),
    note text,
    undoes_id bigint REFERENCES recall_notes(id) ON DELETE RESTRICT,
    created_by bigint,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_recall_notes_block CHECK ((mark_id IS NULL) = (article_object_id IS NOT NULL AND version_n IS NOT NULL)),
    CONSTRAINT ck_recall_notes_how CHECK ((undoes_id IS NULL AND how IN ('phone', 'mail', 'site')) OR (undoes_id IS NOT NULL AND how IS NULL))
);
CREATE INDEX IF NOT EXISTS ix_recall_notes_mark ON recall_notes (mark_id);
CREATE INDEX IF NOT EXISTS ix_recall_notes_article ON recall_notes (article_object_id, version_n);
CREATE UNIQUE INDEX IF NOT EXISTS uq_recall_notes_undoes ON recall_notes (undoes_id);
""")


def downgrade() -> None:
    op.execute("""
DROP TABLE IF EXISTS recall_notes;
ALTER TABLE piece_marks DROP COLUMN IF EXISTS with_id;
""")
