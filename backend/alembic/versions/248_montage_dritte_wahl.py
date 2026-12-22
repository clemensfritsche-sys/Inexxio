"""«Montieren wir dort?» mit vier Antworten (Montage DE/AT, 22.12.2026).

* ``vouchers.assembly`` kennt dazu ``build`` (erst beim Kunden zusammengebaut) und ``deliver`` (nur geliefert). ``attach``
  und ``install`` bleiben, wie sie sind.
* Die Antwort gilt neu auch ohne «Arbeit beim Kunden» (Montage im Warenpreis). Stand an einem Beleg noch eine Wahl von
  früher, obwohl er keine solche Arbeit (mehr) hat, war sie wirkungslos und unsichtbar – sie geht weg, damit sie nicht
  nachträglich etwas umdeutet.

Revision ID: 248
Revises: 247
"""

from alembic import op

revision = "248"
down_revision = "247"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE vouchers DROP CONSTRAINT IF EXISTS vouchers_assembly_check;
ALTER TABLE vouchers ADD CONSTRAINT vouchers_assembly_check
  CHECK (assembly IN ('deliver', 'attach', 'build', 'install'));
UPDATE vouchers v SET assembly = NULL
 WHERE v.assembly IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM voucher_lines l
                    WHERE l.voucher_id = v.id AND l.is_active AND l.kind = 'work' AND l.work_place = 'site');
""")


def downgrade() -> None:
    # Die alte Regel kennt nur zwei Antworten: ``build`` und ``deliver`` heissen dort «noch nicht gewählt».
    op.execute("""
UPDATE vouchers SET assembly = NULL WHERE assembly IN ('deliver', 'build');
ALTER TABLE vouchers DROP CONSTRAINT IF EXISTS vouchers_assembly_check;
ALTER TABLE vouchers ADD CONSTRAINT vouchers_assembly_check CHECK (assembly IN ('attach', 'install'));
""")
