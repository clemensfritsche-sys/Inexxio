"""Das Stück: wem es gehört, solange es bei uns liegt, und sein Schild (Produkte, Reste und Stufe 3 bis 5).

* ``pieces.owner_object_id`` – «Gehört»: jemand anderem, obwohl wir es verkaufen oder brauchen dürfen; leer = wie bisher.
* ``pieces.tag_code`` – sechs zufällige Zeichen, die neben der Nummer auf dem Schild stehen. Jedes bestehende Stück
  bekommt seine hier, jedes neue beim Entstehen; geändert werden sie nie.
* ``web_orders.device_object_id`` – für welches Gerät bestellt ist.
* ``article_sales.model_file_id`` – das grobe 3D-Modell für Website und Geräteseite.
* ``article_sales.price_eur`` – der Euro-Preis eines Teils ohne MWST, für Anfragen aus dem Ausland.

Revision ID: 295
Revises: 294
"""

import sqlalchemy as sa
from alembic import op

revision = "295"
down_revision = "294"
branch_labels = None
depends_on = None

#: Je Zeichen eigener Zufall. Eine neue Spalte mit wechselnder Vorgabe schreibt die Tabelle neu, ohne eine Zeile zu ändern:
#: die Sperre «append-only» bleibt an.
_ONE = "substr('23456789BCDFGHJKMNPQRSTVWXYZ', 1 + get_byte(uuid_send(gen_random_uuid()), 0) % 28, 1)"


def upgrade() -> None:
    op.add_column("pieces", sa.Column("owner_object_id", sa.BigInteger(), nullable=True))
    op.create_index("ix_pieces_owner", "pieces", ["owner_object_id"], postgresql_where=sa.text("owner_object_id IS NOT NULL"))
    op.execute(f"ALTER TABLE pieces ADD COLUMN tag_code VARCHAR(6) NOT NULL DEFAULT ({' || '.join([_ONE] * 6)})")
    op.execute("ALTER TABLE pieces ALTER COLUMN tag_code DROP DEFAULT")
    op.add_column("web_orders", sa.Column("device_object_id", sa.BigInteger(), nullable=True))
    op.add_column("article_sales", sa.Column("price_eur", sa.Numeric(14, 2), nullable=True))
    op.add_column("article_sales", sa.Column("model_file_id", sa.BigInteger(),
                                             sa.ForeignKey("attachments.id", ondelete="RESTRICT"), nullable=True))
    op.create_check_constraint("ck_article_sales_eur", "article_sales", "price_eur > 0")


def downgrade() -> None:
    op.drop_constraint("ck_article_sales_eur", "article_sales")
    op.drop_column("article_sales", "model_file_id")
    op.drop_column("article_sales", "price_eur")
    op.drop_column("web_orders", "device_object_id")
    op.drop_column("pieces", "tag_code")
    op.drop_index("ix_pieces_owner", table_name="pieces")
    op.drop_column("pieces", "owner_object_id")
