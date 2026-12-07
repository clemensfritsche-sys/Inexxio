"""**Die Stufe eines Belegs ist abgeleitet** (``Voucher.stage``): storniert (``cancelled_on``) vor
gestellt (``billed_on``) vor zugesagt (``agreed_on``), sonst Angebot. Die Spalte ``stage`` war
die zweite Wahrheit daneben; das Mapping ist weg, die Spalte folgt im nächsten Deploy
(Zwei-Deploy-Regel, ``docs/backlog.md``). Sie trägt den Vorgabewert ``'offer'`` – eine neue Zeile
ohne Mapping geht also ohne Änderung hinein.

Diese Migration zieht die Daten einmal nach, damit die Ableitung überall dasselbe sagt wie die
Spalte: wo eine Stufe erreicht ist, ihr Datum aber fehlt, steht der letzte bekannte Tag.

Revision ID: 202
Revises: 201
"""

from alembic import op

revision = "202"
down_revision = "201"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""UPDATE vouchers SET agreed_on = coalesce(billed_on, updated_at::date)
                   WHERE stage IN ('agreed', 'billed') AND agreed_on IS NULL""")
    op.execute("""UPDATE vouchers SET billed_on = coalesce(agreed_on, updated_at::date)
                   WHERE stage = 'billed' AND billed_on IS NULL""")
    op.execute("""UPDATE vouchers SET cancelled_on = updated_at::date
                   WHERE stage = 'cancelled' AND cancelled_on IS NULL""")


def downgrade() -> None:
    pass
