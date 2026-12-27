"""Konten beim Anbieter (U117): womit wir dort angemeldet sind – nie ein Passwort.

* ``logins`` – je Konto die fremde Firma, die E-Mail, der Weg hinein, die zweite Bestätigung und die Telefonnummer,
  wie sie beim Anbieter steht. Entfernt heisst ausgeblendet. Eine neue, leere Tabelle.

Revision ID: 297
Revises: 296
"""

from alembic import op

revision = "297"
down_revision = "296"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS logins (
  id bigserial PRIMARY KEY,
  company_object_id bigint NOT NULL,
  email varchar(160),
  via varchar(20) NOT NULL,
  second varchar(20),
  phone varchar(40),
  created_by bigint,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_logins_company_email ON logins (company_object_id, COALESCE(email, '')) WHERE is_active;
""")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS logins")
