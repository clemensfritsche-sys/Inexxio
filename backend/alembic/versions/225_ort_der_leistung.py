"""E5 Runde 2 G – MWST: Ort der Leistung und Steuercodes (``docs/konzept/neubau/mwst-ort-und-codes.md``).

* **Positionsart** ``voucher_lines.kind``: neu ``work`` (Arbeit an einem Gegenstand) neben ``goods`` (Ware)
  und ``service`` (jetzt «Dienstleistung»). **Abbildung bestehender Positionen**: keine – ``goods`` bleibt
  Ware, ``service`` bleibt Dienstleistung. Bisher galt für ``service`` genau die Regel der Dienstleistung
  (Ort = Sitz des Empfängers); eine bestehende Position ändert so weder Code noch Papier. Wer damit Arbeit an
  einem Gegenstand meinte (Service, Reparatur, Prüfung), stellt die Art um, solange nichts gestellt ist –
  gestellte Papiere bleiben, wie sie sind (R60).
* ``voucher_lines.work_place``: der Ort der Arbeit, ``workshop`` (bei INEXXIO) · ``site`` (beim Kunden) –
  Pflicht genau bei ``work`` (``ck_voucher_lines_work_place``).
* ``vouchers.incoterm`` · ``incoterm_place``: die Lieferbedingung (Incoterms 2020) mit benanntem Ort – leer
  erlaubt.
* ``vouchers.assembly``: die Wahl der Montage ausserhalb der Schweiz, ``attach`` (nur aufstellen,
  anschliessen, Probelauf) · ``install`` (eingebaut, angepasst oder Abnahme vor Ort) – leer = nicht gewählt.

Revision ID: 225
Revises: 224
"""

from alembic import op

revision = "225"
down_revision = "224"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE voucher_lines DROP CONSTRAINT IF EXISTS voucher_lines_kind_check;
ALTER TABLE voucher_lines
  ADD CONSTRAINT voucher_lines_kind_check CHECK (kind IN ('service', 'goods', 'work')),
  ADD COLUMN IF NOT EXISTS work_place varchar(10);
ALTER TABLE voucher_lines
  ADD CONSTRAINT voucher_lines_work_place_check CHECK (work_place IN ('workshop', 'site')),
  ADD CONSTRAINT ck_voucher_lines_work_place CHECK ((kind = 'work') = (work_place IS NOT NULL));

ALTER TABLE vouchers
  ADD COLUMN IF NOT EXISTS incoterm varchar(3),
  ADD COLUMN IF NOT EXISTS incoterm_place varchar(100),
  ADD COLUMN IF NOT EXISTS assembly varchar(10);
ALTER TABLE vouchers
  ADD CONSTRAINT vouchers_incoterm_check
    CHECK (incoterm IN ('EXW', 'FCA', 'CPT', 'CIP', 'DAP', 'DPU', 'DDP', 'FAS', 'FOB', 'CFR', 'CIF')),
  ADD CONSTRAINT vouchers_assembly_check CHECK (assembly IN ('attach', 'install'));
""")


def downgrade() -> None:
    raise RuntimeError("225 wird nicht zurückgenommen – eine neue Migration korrigiert.")
