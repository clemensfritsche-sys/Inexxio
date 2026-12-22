"""Mitmachen und Zuordnen (Inhaber 22.12.2026): mehrere Personen an einem Schritt, Zeit nachträglich zuordnen.

* ``task_focus``: an einem **Schritt eines Auftrags** (``step:…``) dürfen mehrere sein; jede andere Aufgabe hat weiter
  höchstens eine Person – der eindeutige Index gilt nur noch für sie.
* ``task_takes.until``: eine zugeordnete Spanne (von ``at`` bis ``until``) – sie gilt vor dem, was «Nehmen» sagte.

Rückweg: von mehreren Personen an einem Schritt bleibt, wer zuerst da war. Zugeordnete Spannen würden ohne ihr Ende als
«Nehmen» gelesen – sie gehen weg (die Stempel und der Lohn sind davon nie berührt).

Revision ID: 249
Revises: 248
"""

from alembic import op

revision = "249"
down_revision = "248"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
DROP INDEX IF EXISTS uq_task_focus_task;
CREATE UNIQUE INDEX uq_task_focus_task ON task_focus (task_key)
  WHERE task_key IS NOT NULL AND task_key NOT LIKE 'step:%';
CREATE INDEX ix_task_focus_task ON task_focus (task_key) WHERE task_key IS NOT NULL;
ALTER TABLE task_takes ADD COLUMN until TIMESTAMPTZ;
ALTER TABLE task_takes ADD CONSTRAINT ck_task_takes_until CHECK (until IS NULL OR until > at);
""")


def downgrade() -> None:
    op.execute("""
UPDATE task_focus f SET task_key = NULL
 WHERE f.task_key IS NOT NULL
   AND EXISTS (SELECT 1 FROM task_focus o WHERE o.task_key = f.task_key
                AND (o.since, o.person_object_id) < (f.since, f.person_object_id));
DROP INDEX IF EXISTS ix_task_focus_task;
DROP INDEX IF EXISTS uq_task_focus_task;
CREATE UNIQUE INDEX uq_task_focus_task ON task_focus (task_key) WHERE task_key IS NOT NULL;
ALTER TABLE task_takes DISABLE TRIGGER USER;
DELETE FROM task_takes WHERE until IS NOT NULL;
ALTER TABLE task_takes ENABLE TRIGGER USER;
ALTER TABLE task_takes DROP CONSTRAINT ck_task_takes_until;
ALTER TABLE task_takes DROP COLUMN until;
""")
