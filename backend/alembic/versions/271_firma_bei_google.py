"""``company_settings.maps_url`` und ``opening_hours``: Google-Maps-Profil und Öffnungszeiten einer eigenen Gesellschaft.

Beim Betreiber der Website stehen die Zeiten, die der Inhaber am 24.12.2026 bestätigt hat (dieselben wie bei Google). Wer
Betreiber ist, bestimmt dieselbe Regel wie ``sites.find_operator``: der gewählte, sonst die älteste eigene, offene.

Revision ID: 271
Revises: 270
"""

from alembic import op

revision = "271"
down_revision = "270"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE company_settings ADD COLUMN maps_url varchar(1000), ADD COLUMN opening_hours varchar(200)")
    op.execute("""
        UPDATE company_settings SET opening_hours = 'Mo–Fr 07:30–17:00'
        WHERE opening_hours IS NULL AND id = (
            SELECT id FROM company_settings WHERE is_active AND is_own ORDER BY is_operator DESC, id LIMIT 1)""")


def downgrade() -> None:
    op.execute("ALTER TABLE company_settings DROP COLUMN maps_url, DROP COLUMN opening_hours")
