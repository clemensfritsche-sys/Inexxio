"""Entscheid des Inhabers 20.12.2026: der Name gehört zur Fassung, die Einheit ist eine feste Liste,
am Auftrag steht, ob für die Firma oder privat bestellt wird.

* ``versions.name`` – **der Name gehört zur Fassung** (R19): jede Fassung hält ihren Namen fest;
  bestehende Fassungen bekommen den heutigen Namen ihrer Vorlage. ``templates.name`` ist nur noch der
  Name des Entwurfs **vor** der ersten Fassung – danach leer (sonst stünde der Name zweimal).
* ``voucher_lines.unit`` – **eine Einheit aus der festen Liste** (``domain/money.UNITS``): gängige
  Schreibweisen werden abgebildet («Stück», «St.», «pce» → «Stk»; «Std», «Stunden» → «h»; «psch» →
  «Pauschal» …), leer und alles Unbekannte → «Stk». Ein Papier ändert sich dadurch nicht (es ist
  eingefroren); eine offene Offerte, deren Einheit sich so ändert, gilt danach als «verändert».
* ``orders.business`` – **bestellt für die Firma oder privat**: bestehende Aufträge wie bisher abgeleitet
  (die Person ist einer Firma zugeordnet → Firma).

``versions`` ist append-only (``domain/log.APPEND_ONLY``): der Trigger ruht nur für das Nachtragen des
Namens.

Revision ID: 220
Revises: 219
"""

from alembic import op

revision = "220"
down_revision = "219"
branch_labels = None
depends_on = None

_GUARD = ("IF EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_versions_append_only') THEN "
          "ALTER TABLE versions {verb} TRIGGER trg_versions_append_only; END IF;")

#: Schreibweise (klein, ohne Rand) → Einheit der Liste. Alles andere → «Stk».
_UNITS = {
    "Stk": ("stk", "stk.", "stück", "stueck", "st", "st.", "pce", "pcs", "pc", "stck"),
    "h": ("h", "std", "std.", "stunde", "stunden", "hr", "hrs"),
    "m": ("m", "meter"),
    "m²": ("m2", "m²", "qm"),
    "m³": ("m3", "m³", "cbm"),
    "kg": ("kg",),
    "l": ("l", "lt", "liter"),
    "km": ("km",),
    "Pauschal": ("pauschal", "pauschale", "psch", "psch.", "pausch.", "ls"),
}


def _unit_case() -> str:
    whens = " ".join(
        "WHEN lower(btrim(unit)) IN (" + ", ".join(f"'{w}'" for w in words) + f") THEN '{sign}'"
        for sign, words in _UNITS.items())
    return f"CASE {whens} ELSE 'Stk' END"


def upgrade() -> None:
    op.execute(f"""
DO $m$ BEGIN
{_GUARD.format(verb="DISABLE")}
ALTER TABLE versions ADD COLUMN IF NOT EXISTS name varchar(200);
UPDATE versions v SET name = t.name FROM templates t
 WHERE t.object_id = v.thing_object_id AND v.name IS NULL;
UPDATE versions SET name = 'Ohne Name' WHERE name IS NULL OR btrim(name) = '';
ALTER TABLE versions ALTER COLUMN name SET NOT NULL;
{_GUARD.format(verb="ENABLE")}
END $m$;

ALTER TABLE templates ALTER COLUMN name DROP NOT NULL;
UPDATE templates t SET name = NULL
 WHERE EXISTS (SELECT 1 FROM versions v WHERE v.thing_object_id = t.object_id);

UPDATE voucher_lines SET unit = {_unit_case()};
ALTER TABLE voucher_lines ALTER COLUMN unit SET NOT NULL;

ALTER TABLE orders ADD COLUMN IF NOT EXISTS business boolean;
UPDATE orders o SET business = EXISTS (
  SELECT 1 FROM user_profiles u
   WHERE u.object_id = o.party_object_id AND u.company_object_id IS NOT NULL)
 WHERE business IS NULL;
ALTER TABLE orders ALTER COLUMN business SET NOT NULL;
""")


def downgrade() -> None:
    raise RuntimeError("220 lässt sich nicht zurückdrehen – der Name steht an der Fassung.")
