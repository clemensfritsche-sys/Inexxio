"""Beleg einfach: die stellende Gesellschaft folgt aus dem Land der Anschrift.

Bis hier setzte die Anlage eines Belegs die Gesellschaft des Freigebenden
(``issuer_company_id``), und das Verb «issuer» wählte von Hand. Jetzt ist sie bis zur Zusage
eine Ableitung (``voucher_head.issuer_company`` → ``sites.company_for_country``) und wird erst
mit der Zusage eingefroren. Belege im Entwurf, die noch nichts hinausgaben (keine Offerte,
``offered_hash`` leer), verlieren ihren vorgesetzten Wert; was schon angeboten, zugesagt,
berechnet oder storniert ist, bleibt bei seiner Gesellschaft.

Revision ID: 213
Revises: 212
"""

from alembic import op

revision = "213"
down_revision = "212"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""UPDATE vouchers SET issuer_company_id = NULL
                  WHERE issuer_company_id IS NOT NULL AND offered_hash IS NULL
                    AND agreed_on IS NULL AND billed_on IS NULL AND cancelled_on IS NULL""")


def downgrade() -> None:
    pass
