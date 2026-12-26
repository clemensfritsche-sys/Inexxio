"""Der Direktkauf auf der Website (Produkte, Stufe 2) – ausgeschaltet, bis der Admin ihn einschaltet.

* ``web_orders`` – der Bestellzettel: was jemand zu welchem Preis bestellt hat; der Auftrag entsteht mit der Zahlung.
* ``article_sales`` – Gewicht und Masse des verpackten Teils (daraus der Versand).
* ``company_settings`` – der Schalter, die Pause, die zwei Versandpreise und die Vorlage der Aufträge.

Revision ID: 294
Revises: 293
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "294"
down_revision = "293"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "web_orders",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("token", sa.String(64), nullable=False),
        sa.Column("article_object_id", sa.BigInteger(), nullable=False),
        sa.Column("company_object_id", sa.BigInteger(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(14, 2), nullable=False),
        sa.Column("shipping", sa.Numeric(14, 2), nullable=False),
        sa.Column("pickup", sa.Boolean(), nullable=False),
        sa.Column("language", sa.String(2), nullable=False),
        sa.Column("terms_object_id", sa.BigInteger(), nullable=True),
        sa.Column("session_id", sa.String(255), nullable=True),
        sa.Column("order_id", sa.BigInteger(), sa.ForeignKey("orders.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("buyer", JSONB(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("token", name="web_orders_token_key"),
        sa.UniqueConstraint("session_id", name="web_orders_session_id_key"),
        sa.UniqueConstraint("order_id", name="web_orders_order_id_key"),
        sa.CheckConstraint("quantity > 0", name="ck_web_orders_quantity"),
        sa.CheckConstraint("price > 0 AND shipping >= 0", name="ck_web_orders_amounts"),
    )
    op.create_index("ix_web_orders_article", "web_orders", ["article_object_id"])
    op.add_column("article_sales", sa.Column("weight_kg", sa.Numeric(8, 3), nullable=True))
    for side in ("length_cm", "width_cm", "height_cm"):
        op.add_column("article_sales", sa.Column(side, sa.Integer(), nullable=True))
    op.create_check_constraint("ck_article_sales_parcel", "article_sales",
                               "weight_kg > 0 AND length_cm > 0 AND width_cm > 0 AND height_cm > 0")
    op.add_column("company_settings", sa.Column("shop_open", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("company_settings", sa.Column("shop_paused_until", sa.Date(), nullable=True))
    op.add_column("company_settings", sa.Column("shop_parcel", sa.Numeric(8, 2), nullable=True))
    op.add_column("company_settings", sa.Column("shop_bulky", sa.Numeric(8, 2), nullable=True))
    op.add_column("company_settings", sa.Column("shop_template_object_id", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    for col in ("shop_template_object_id", "shop_bulky", "shop_parcel", "shop_paused_until", "shop_open"):
        op.drop_column("company_settings", col)
    op.drop_constraint("ck_article_sales_parcel", "article_sales")
    for col in ("height_cm", "width_cm", "length_cm", "weight_kg"):
        op.drop_column("article_sales", col)
    op.drop_table("web_orders")
