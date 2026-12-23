"""Stille Spalten und Indizes fallen (Zwei-Deploy-Regel, zweiter Schritt).

Kein Modell kennt sie mehr, auch nicht der Stand der Produktion (Migration 260):

* ``articles.activated`` · ``acquisition_value`` (samt ``ck_articles_acquisition_value``) · ``acquisition_date``: die
  Anlage gehört ans Stück (240).
* ``user_profiles.notification_email`` · ``notification_inapp``: Vorlieben ohne Leser (244).
* ``ledger_closings.document_id``: das Papier zum Gegenlesen des Kontenplans gibt es nicht mehr (256).

Indizes: ``ix_log_loop_next`` · ``ix_log_loop`` gelten für Ereignisse der alten Wiederholung, die niemand mehr schreibt
oder liest (die neue steht in ``order_loops``); ``ix_recording_chunks_recording`` ist der Anfang von
``uq_recording_chunks_piece``.

Kein Trigger und keine Funktion nennt eine dieser Spalten (der Log-Trigger liest die Zeile, wie sie ist). Ein ``DROP
COLUMN`` ändert keine Zeile: an ``ledger_closings`` (append-only) greift kein Trigger, und was darin stand, steht im Log.

Revision ID: 261
Revises: 260
"""

from alembic import op

revision = "261"
down_revision = "260"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE articles DROP COLUMN activated, DROP COLUMN acquisition_value, "
               "DROP COLUMN acquisition_date")          # der CHECK über acquisition_value fällt mit
    op.execute("ALTER TABLE user_profiles DROP COLUMN notification_email, DROP COLUMN notification_inapp")
    op.execute("ALTER TABLE ledger_closings DROP COLUMN document_id")
    op.execute("DROP INDEX IF EXISTS ix_log_loop_next")
    op.execute("DROP INDEX IF EXISTS ix_log_loop")
    op.execute("DROP INDEX IF EXISTS ix_recording_chunks_recording")


def downgrade() -> None:
    """Die Spalten kommen leer zurück (die Werte stehen im Log)."""
    op.execute("CREATE INDEX ix_recording_chunks_recording ON recording_chunks (recording)")
    op.execute("CREATE INDEX ix_log_loop ON log (object_id, event) "
               "WHERE event IN ('loop.set', 'loop.next', 'loop.ended', 'loop.agreed')")
    op.execute("CREATE UNIQUE INDEX ix_log_loop_next ON log (((payload ->> 'from')::bigint)) "
               "WHERE event = 'loop.next'")
    op.execute("ALTER TABLE ledger_closings ADD COLUMN document_id bigint REFERENCES documents (id) ON DELETE RESTRICT")
    op.execute("ALTER TABLE user_profiles ADD COLUMN notification_email boolean NOT NULL DEFAULT true, "
               "ADD COLUMN notification_inapp boolean NOT NULL DEFAULT true")
    op.execute("ALTER TABLE articles ADD COLUMN activated boolean NOT NULL DEFAULT false, "
               "ADD COLUMN acquisition_value numeric(14, 2), ADD COLUMN acquisition_date date, "
               "ADD CONSTRAINT ck_articles_acquisition_value CHECK (acquisition_value IS NULL OR acquisition_value >= 0)")
