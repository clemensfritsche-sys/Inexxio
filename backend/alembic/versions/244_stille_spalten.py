"""Stille Spalten und eine stille Tabelle fallen (Zwei-Deploy-Regel, zweiter Schritt).

Kein Modell kennt sie mehr – auch nicht der Stand der Produktion (``main`` b0459591):

* ``time_contracts``: ``notice_months``, ``probation_notice_days``, ``no_overtime_surcharge`` (Fristen und Zuschlag
  nach Gesetz), ``exit_kind``, ``exit_reason``, ``arg_group`` (Austritt nur über die Kündigung, eine Lohnart),
  ``company_object_id`` (die Anstellung ist bei der Firma der Person).
* ``site_hits.value`` und die Zeilen der Messungen, die niemand mehr liest (Lesezeit, Ladezeit, Formular-Schritte).
* ``templates.branch``, ``orders.branch`` (die Sparte).
* Tabelle ``document_links`` (der Link gehört seit 205 zur Mail, ``mail_links``).

Dazu der **erste** Schritt für ``user_profiles.notification_email`` · ``notification_inapp``: das Modell kennt sie nicht
mehr; bis sie im nächsten Release fallen, füllt die Datenbank sie selbst (``DEFAULT true``).

``time_contracts`` ist append-only: ein ``DROP COLUMN`` ist keine Änderung einer Zeile, der Trigger greift nicht, und im
Log entsteht nichts – was darin stand, steht dort schon.

Revision ID: 244
Revises: 243
"""

from alembic import op

revision = "244"
down_revision = "243"
branch_labels = None
depends_on = None

COLUMNS = {
    "time_contracts": ("notice_months", "probation_notice_days", "no_overtime_surcharge", "exit_kind", "exit_reason",
                       "arg_group", "company_object_id"),
    "site_hits": ("value",),
    "templates": ("branch",),
    "orders": ("branch",),
}
#: Messungen, die seit dem 15.12.2026 niemand mehr schreibt oder liest.
OLD_KINDS = ("leave", "lcp", "cls", "form_view", "form_start", "form_step")


def upgrade() -> None:
    kinds = ", ".join(f"'{k}'" for k in OLD_KINDS)
    op.execute(f"DELETE FROM site_hits WHERE kind IN ({kinds})")
    for table, columns in COLUMNS.items():
        op.execute(f"ALTER TABLE {table} " + ", ".join(f"DROP COLUMN IF EXISTS {c}" for c in columns))
    op.execute("DROP TABLE IF EXISTS document_links")
    op.execute("ALTER TABLE user_profiles ALTER COLUMN notification_email SET DEFAULT true, "
               "ALTER COLUMN notification_inapp SET DEFAULT true")


def downgrade() -> None:
    raise RuntimeError("244 lässt sich nicht zurückdrehen – Rückfall ist die Revision davor.")
