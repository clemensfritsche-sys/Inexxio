"""Eine gegengebuchte Einfuhr lässt sich neu buchen (Treuhand-Runde 22.12.2026).

Das Journal ist append-only: die falsche Einfuhr bleibt stehen, ihre Gegenbuchung hebt sie auf. Danach muss dasselbe
Papier mit derselben Nummer ein zweites Mal gebucht werden können – bisher hielten das zwei eindeutige Indizes ab.

* ``money_events.booking_no`` – die wievielte Buchung dieses Papiers (1, nach einer Gegenbuchung 2 …); mehr als 1 nur
  an einer Einfuhr (``ck_money_events_booking_no``).
* ``uq_money_events_document`` (ersetzt ``money_events_document_id_key``) und ``uq_money_events_supplier_number``
  tragen sie mit: jede andere Doppelbuchung weist die Datenbank weiter ab.

Bestehende Zeilen bekommen 1; an den Buchungen ändert sich nichts.

Revision ID: 246
Revises: 243
"""

from alembic import op

revision = "246"
down_revision = "243"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE money_events ADD COLUMN IF NOT EXISTS booking_no smallint NOT NULL DEFAULT 1;
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_booking_no;
ALTER TABLE money_events ADD CONSTRAINT ck_money_events_booking_no
  CHECK (booking_no = 1 OR (booking_no > 1 AND kind = 'import'));

CREATE UNIQUE INDEX IF NOT EXISTS uq_money_events_document ON money_events (document_id, booking_no);
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS money_events_document_id_key;

DROP INDEX IF EXISTS uq_money_events_supplier_number;
CREATE UNIQUE INDEX uq_money_events_supplier_number
  ON money_events (company_object_id, party_object_id, supplier_number, booking_no)
  WHERE kind IN ('supplier_invoice', 'import');
""")


def downgrade() -> None:
    # Gibt es schon eine zweite Buchung desselben Papiers, weist die Datenbank das ab – richtig so.
    op.execute("""
DROP INDEX IF EXISTS uq_money_events_supplier_number;
CREATE UNIQUE INDEX uq_money_events_supplier_number ON money_events (company_object_id, party_object_id, supplier_number)
  WHERE kind IN ('supplier_invoice', 'import');
ALTER TABLE money_events ADD CONSTRAINT money_events_document_id_key UNIQUE (document_id);
DROP INDEX IF EXISTS uq_money_events_document;
ALTER TABLE money_events DROP CONSTRAINT IF EXISTS ck_money_events_booking_no;
ALTER TABLE money_events DROP COLUMN IF EXISTS booking_no;
""")
