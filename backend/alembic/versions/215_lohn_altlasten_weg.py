"""Lohn und Zeit: Altlasten weg (Inhaber 16.12.2026 – noch nichts Echtes erfasst, die Daten müssen
nicht rückwärtskompatibel sein). Danach gibt es nur noch die gültige Form:

* **Jeder Vertrag trägt den Lohn und Stunden** – ein alter Austrittsvertrag (0 h) und ein Vertrag
  «nur Zeit» (ohne Monatslohn) verschwinden; dazu, was sie berichtigten (es galt nie). Ein Vertrag, der
  einen von ihnen berichtigte, steht danach für sich. ``monthly_wage`` wird ``NOT NULL``. Das Ende einer
  Anstellung ist allein die Kündigung (Personalangabe ``notice``).
* **Die Absenzart «eltern»** (vor Lohn 2b ohne Unterscheidung erfasst) verschwindet samt ihren
  Ersatz-Einträgen und Rücknahmen.
* **Die Übernahme der Krankheitstage von HS Steiner** (Personalangabe ``sick_days_taken``) verschwindet.

Die Tabellen sind append-only (``domain/log.APPEND_ONLY``): der Trigger ruht nur für diese Zeilen. Das
Log hält jede gelöschte Zeile selbst fest (Handelnder: die Migration).

Revision ID: 215
Revises: 214
"""

from alembic import op

revision = "215"
down_revision = "214"
branch_labels = None
depends_on = None

_GUARDED = ("time_contracts", "time_entries", "staff_facts")


def _guard(on: bool) -> str:
    verb = "ENABLE" if on else "DISABLE"
    return "\n".join(
        f"IF EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_{t}_append_only') THEN "
        f"ALTER TABLE {t} {verb} TRIGGER trg_{t}_append_only; END IF;" for t in _GUARDED)


def _leaves_first(table: str, where: str) -> str:
    """Die Zeilen ``where`` löschen, je zuerst die, die keine andere ersetzt (``replaces_id``
    zeigt mit ``RESTRICT`` auf die ersetzte Zeile)."""
    return (f"LOOP DELETE FROM {table} x WHERE x.id IN (SELECT id FROM {where}) AND NOT EXISTS "
            f"(SELECT 1 FROM {table} y WHERE y.replaces_id = x.id); EXIT WHEN NOT FOUND; END LOOP;")


def upgrade() -> None:
    op.execute(f"""
DO $m$ BEGIN
{_guard(False)}

-- Verträge: 0 h oder ohne Lohn, dazu jede Zeile, die sie berichtigten (galt nie). Ein Vertrag, der
-- einen von ihnen berichtigte, steht danach für sich.
CREATE TEMP TABLE gone_contracts ON COMMIT DROP AS
WITH RECURSIVE gone(id, replaces_id) AS (
  SELECT id, replaces_id FROM time_contracts WHERE weekly_minutes = 0 OR monthly_wage IS NULL
  UNION
  SELECT c.id, c.replaces_id FROM time_contracts c JOIN gone g ON c.id = g.replaces_id
) SELECT id FROM gone;
UPDATE time_contracts SET replaces_id = NULL
 WHERE replaces_id IN (SELECT id FROM gone_contracts)
   AND id NOT IN (SELECT id FROM gone_contracts);
{_leaves_first("time_contracts", "gone_contracts")}

-- Absenzen «eltern» mit allem, was sie ersetzt (Ende ändern, Rücknahme).
CREATE TEMP TABLE gone_entries ON COMMIT DROP AS
WITH RECURSIVE gone(id) AS (
  SELECT id FROM time_entries WHERE art = 'eltern'
  UNION
  SELECT e.id FROM time_entries e JOIN gone g ON e.replaces_id = g.id
) SELECT id FROM gone;
{_leaves_first("time_entries", "gone_entries")}

-- Krankheitstage bei Steiner (eine Kette derselben Art).
CREATE TEMP TABLE gone_facts ON COMMIT DROP AS
SELECT id FROM staff_facts WHERE kind = 'sick_days_taken';
{_leaves_first("staff_facts", "gone_facts")}

{_guard(True)}
END $m$;
ALTER TABLE time_contracts ALTER COLUMN monthly_wage SET NOT NULL;
""")


def downgrade() -> None:
    raise RuntimeError("215 lässt sich nicht zurückdrehen – die Altlasten sind gelöscht.")
