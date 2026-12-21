"""E6-2 «Einfuhr, Bezugsteuer, Einstand» (Bau-Soll ``docs/konzept/neubau/e5b-e6-ausland-ausgaben.md`` §4, §6).

* ``voucher_lines.kind`` dazu ``landed`` («Bezugskosten» – nur an einer Lieferantenrechnung am Auftrag; dass sie nur
  am Auftrag steht, prüft der Dienst, der Datenbank fehlt der Bezug – Invariante I36).
* ``voucher_lines.money_event_id`` – die Lieferantenrechnung, mit der eine Position gebucht ist: ihr Kurs macht die
  Franken der Position und damit den Einstand. Datenänderung: die Positionen der Ausgabe-Belege aus E6-1 bekommen
  die Lieferantenrechnung ihres Belegs, die ihnen zeitlich am nächsten liegt (sie entstanden in derselben Anfrage).
* Die Einfuhr (``money_events.kind = 'import'``) braucht nichts Neues: Art, Dokument, Nummer und Fälligkeit stehen
  seit 229.

Revision ID: 230
Revises: 229
"""

from alembic import op

revision = "230"
down_revision = "229"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS voucher_lines_kind_check;
ALTER TABLE voucher_lines ADD CONSTRAINT voucher_lines_kind_check
  CHECK (kind IN ('service', 'goods', 'work', 'cost', 'landed'));

ALTER TABLE voucher_lines ADD COLUMN IF NOT EXISTS money_event_id bigint;
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS voucher_lines_money_event_id_fkey;
ALTER TABLE voucher_lines ADD CONSTRAINT voucher_lines_money_event_id_fkey
  FOREIGN KEY (money_event_id) REFERENCES money_events (id) ON DELETE RESTRICT;
CREATE INDEX IF NOT EXISTS ix_voucher_lines_event ON voucher_lines (money_event_id);

UPDATE voucher_lines l
   SET money_event_id = (
       SELECT e.id FROM money_events e
        WHERE e.voucher_id = l.voucher_id AND e.kind = 'supplier_invoice'
        ORDER BY abs(extract(epoch FROM e.created_at - l.created_at)), e.id
        LIMIT 1)
 WHERE l.money_event_id IS NULL
   AND EXISTS (SELECT 1 FROM vouchers v WHERE v.id = l.voucher_id AND v.direction = 'out');
""")


def downgrade() -> None:
    raise RuntimeError("230 wird nicht zurückgenommen – eine neue Migration korrigiert.")
