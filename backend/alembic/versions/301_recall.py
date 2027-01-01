"""Rückruf (Inhaber 31.12.2026, U137): wer etwas Gesperrtes draussen hat, wird informiert.

* ``recall_notes`` – «Kunde informiert»: zu welcher Sperre (die Marke am Stück, oder Artikel und Fassung), welcher Kunde, was er
  davon hatte, wie, freiwillig eine Notiz. Zurücknehmen ist eine neue Zeile (``undoes_id``). append-only.
* ``piece_marks.with_id`` – die Marke, mit der zusammen gesperrt wurde: Dose und abgeteilte Teile sind EINE Sperre. Leer = für
  sich allein; bestehende Zeilen ändern sich nicht. Neue Art ``cleared`` («Rückruf aufgehoben»): am Zustand ändert sie nichts.

Revision ID: 301
Revises: 300
"""

from alembic import op

revision = "301"
down_revision = "300"
branch_labels = None
depends_on = None


#: An einem verschrotteten Stück entsteht nichts mehr (298) – ausser «Rückruf aufgehoben»: am Stück ändert es nichts.
FINAL = """
CREATE OR REPLACE FUNCTION piece_final() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  last text;
  undo boolean := TG_TABLE_NAME = 'piece_marks' AND to_jsonb(NEW) ->> 'kind' = 'restored';
BEGIN
@@  SELECT kind INTO last FROM piece_marks
   WHERE piece_id = NEW.piece_id AND kind IN ('scrapped', 'void', 'restored') ORDER BY id DESC LIMIT 1;
  IF COALESCE(last IN ('scrapped', 'void'), false) <> undo THEN
    RAISE EXCEPTION '%', CASE WHEN undo THEN 'Das Stück ist nicht verschrottet – zurückzunehmen gibt es nichts.'
      ELSE 'Das Stück ist verschrottet – an ihm entsteht nichts mehr.' END USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END; $$;
"""
CLEARED = """  IF TG_TABLE_NAME = 'piece_marks' AND to_jsonb(NEW) ->> 'kind' = 'cleared' THEN
    RETURN NEW;
  END IF;
"""


def upgrade() -> None:
    op.get_bind().exec_driver_sql(FINAL.replace("@@", CLEARED).replace("%", "%%"))
    op.execute("""
ALTER TABLE piece_marks ADD COLUMN IF NOT EXISTS with_id bigint REFERENCES piece_marks(id) ON DELETE RESTRICT;
ALTER TABLE piece_marks DROP CONSTRAINT IF EXISTS ck_piece_marks_kind;
ALTER TABLE piece_marks ADD CONSTRAINT ck_piece_marks_kind CHECK (kind IN ('blocked', 'released', 'scrapped', 'void', 'restored', 'cleared'));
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
    op.get_bind().exec_driver_sql(FINAL.replace("@@", "").replace("%", "%%"))
    op.execute("""
DROP TABLE IF EXISTS recall_notes;
ALTER TABLE piece_marks DROP COLUMN IF EXISTS with_id;
""")
