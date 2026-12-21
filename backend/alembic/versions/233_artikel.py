"""E8 «Artikel mit Fassung» (Bauplan E8, R9, R19–R23, Tore T1 und T9).

* ``articles`` – der Artikel: Objektnummer, Name des Entwurfs (bis zur ersten Fassung), der ersetzte Artikel
  (``replaces_object_id``, eindeutig – R20 «austauschbar: Nein»), Mindestbestand, Prüfintervall, Garantie, «aktiviert»
  mit Anschaffungswert und -datum. Was er IST, steht in seinen Fassungen (``versions``, dieselbe Tabelle wie die
  Vorlage, append-only).
* ``version_confirmations`` – die Bestätigung einer Fassung durch die zweite Person (T9), je Fassung einmal,
  append-only (Trigger beim Start aus ``domain/log.APPEND_ONLY``).
* Keine Datenänderung: es gibt noch keinen Artikel.

Revision ID: 233
Revises: 232
"""

from alembic import op

revision = "233"
down_revision = "232"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE IF NOT EXISTS articles (
  id bigserial PRIMARY KEY,
  object_id bigint NOT NULL UNIQUE,
  name varchar(200),
  created_by bigint,
  replaces_object_id bigint UNIQUE,
  min_stock numeric(14, 3),
  check_months integer,
  warranty_months integer,
  activated boolean NOT NULL DEFAULT false,
  acquisition_value numeric(14, 2),
  acquisition_date date,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now(),
  CONSTRAINT ck_articles_replaces CHECK (replaces_object_id IS NULL OR replaces_object_id <> object_id),
  CONSTRAINT ck_articles_min_stock CHECK (min_stock IS NULL OR min_stock >= 0),
  CONSTRAINT ck_articles_check_months CHECK (check_months IS NULL OR check_months BETWEEN 1 AND 240),
  CONSTRAINT ck_articles_warranty_months CHECK (warranty_months IS NULL OR warranty_months BETWEEN 1 AND 240),
  CONSTRAINT ck_articles_acquisition_value CHECK (acquisition_value IS NULL OR acquisition_value >= 0)
);
CREATE TABLE IF NOT EXISTS version_confirmations (
  id bigserial PRIMARY KEY,
  version_id bigint NOT NULL UNIQUE REFERENCES versions (id) ON DELETE RESTRICT,
  confirmed_by bigint NOT NULL,
  created_at timestamp with time zone NOT NULL DEFAULT now(),
  updated_at timestamp with time zone NOT NULL DEFAULT now()
);
""")


def downgrade() -> None:
    raise RuntimeError("233 wird nicht zurückgenommen – eine neue Migration korrigiert.")
