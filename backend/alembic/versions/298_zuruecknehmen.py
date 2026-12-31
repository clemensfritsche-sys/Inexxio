"""Ein Vertipper am Stück lässt sich zurücknehmen; zu viel Angelegtes «gab es nie»; Abteilen im laufenden Auftrag.

* ``piece_marks`` – zwei Marken mehr: ``void`` (gab es nie) und ``restored`` (das Verschrotten oder «gab es nie» davor ist
  zurückgenommen). Weiter append-only: die alte Zeile bleibt stehen.
* ``piece_final`` – an einem verschrotteten Stück und an einem, das es nie gab, entsteht nur noch eines: ``restored``. Danach
  geht es weiter wie davor.
* ``pieces`` – auch der Teil eines Stücks des Kunden bleibt seins: ein Teil trägt ``parent_id``, die Herkunft darf aber
  «vom Kunden» heissen.

Revision ID: 298
Revises: 297
"""

from alembic import op

revision = "298"
down_revision = "297"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE piece_marks DROP CONSTRAINT IF EXISTS ck_piece_marks_kind;
ALTER TABLE piece_marks ADD CONSTRAINT ck_piece_marks_kind
  CHECK (kind IN ('blocked', 'released', 'scrapped', 'void', 'restored'));

ALTER TABLE pieces DROP CONSTRAINT IF EXISTS ck_pieces_split;
ALTER TABLE pieces ADD CONSTRAINT ck_pieces_split
  CHECK (CASE WHEN parent_id IS NULL THEN origin <> 'split' ELSE origin IN ('split', 'customer') END);

CREATE OR REPLACE FUNCTION piece_final() RETURNS trigger AS $fn$
DECLARE
  last text;
  undo boolean := TG_TABLE_NAME = 'piece_marks' AND to_jsonb(NEW) ->> 'kind' = 'restored';
BEGIN
  SELECT kind INTO last FROM piece_marks
   WHERE piece_id = NEW.piece_id AND kind IN ('scrapped', 'void', 'restored') ORDER BY id DESC LIMIT 1;
  IF COALESCE(last IN ('scrapped', 'void'), false) <> undo THEN
    RAISE EXCEPTION '%', CASE WHEN undo THEN 'Das Stück ist nicht verschrottet – zurückzunehmen gibt es nichts.'
      ELSE 'Das Stück ist verschrottet – an ihm entsteht nichts mehr.' END USING ERRCODE = 'check_violation';
  END IF;
  RETURN NEW;
END; $fn$ LANGUAGE plpgsql;
""")


def downgrade() -> None:
    raise RuntimeError("298 wird nicht zurückgenommen – eine neue Migration korrigiert.")
