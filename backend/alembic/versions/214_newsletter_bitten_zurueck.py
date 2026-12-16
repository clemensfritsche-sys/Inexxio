"""Newsletter ohne Anmeldeseite: wartende Bitten um Bestätigung gehen nicht mehr hinaus.

Die Anmeldeseite der Website ist entfernt (16.12.2026, Bots trugen fremde Adressen ein). Eine
Bitte an eine blosse Adresse ging sofort hinaus (``mailbox.send_direct``) – davon wartet nichts.
Eine Bitte an eine bekannte Person war eine Nachricht ``outgoing``, die ``mailbox.send_due``
hinausschickt; was davon noch wartet (Postfach getrennt, Gmail wies ab), wird zurückgezogen wie
ein Newsletter ohne Einwilligung beim Senden (``mailbox.send``): ``outgoing`` aus und Soft-Delete
– sie ging nie hinaus. Erkannt an Betreff (in jeder Sprache) und dem Bestätigungslink im Text;
die Eingangsbestätigung einer Anfrage («Danke für Ihre Anfrage») bleibt. Das Log hält jede
geänderte Zeile selbst fest (Handelnder: die Migration).

Revision ID: 214
Revises: 213
"""

from alembic import op

revision = "214"
down_revision = "213"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""UPDATE messages SET outgoing = false, is_active = false
                  WHERE outgoing AND is_active AND gmail_id IS NULL AND NOT newsletter
                    AND subject IN ('Post von INEXXIO', 'Courrier d''INEXXIO',
                                    'Mail from INEXXIO', 'Posta da INEXXIO')
                    AND body LIKE '%/api/v1/newsletter/confirm?t=%'""")


def downgrade() -> None:
    pass
