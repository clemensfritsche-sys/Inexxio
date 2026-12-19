"""Neubau E2 (Bauplan §4 E2, D2): **die Tabellen des alten Kerns fallen.**

E1 hat den Code des alten Kerns entfernt, seine Tabellen standen still (``PENDING_DROP_TABLES``). Jetzt:

* **Prüfung zuerst (nur Produktion):** hat eine Kern-Tabelle Zeilen, bricht die Migration ab – der
  Dienst startet nicht, Cloud Run behält die alte Revision (E1), nichts ist verloren (Bauplan §7.3).
  Auf Dev und in Tests sind die Testdaten des alten Kerns bewusst verloren (Bauplan E1, RP4).
* ``DROP VIEW process_log``, die 13 Tabellen, die Funktion ``instance_units_terminal_guard``.
* ``task_focus``: Aufgaben des alten Kerns (``step:`` · ``pay:`` · ``loop:``) sind frei.
* ``objects``: die alten Typen heissen ``*_alt`` – ihre Nummern bleiben vergeben (nie ein zweites Mal),
  zeigen aber nie auf die neuen Tabellen gleichen Namens (``services/objects.GONE``).
* ``user_profiles.competences``: die alten Wörter werden die Fähigkeiten (Zielbild Glossar 18, E-4):
  Kommunizieren und Verrechnen → Büro, Bewegen → Lager, Prüfen fällt weg (wer prüft, sagt der
  Prüfpunkt); Konstruieren bekommt der Admin, damit niemand ohne Freigabe dasteht (R23).

Revision ID: 216
Revises: 215
"""

import os

from alembic import op

revision = "216"
down_revision = "215"
branch_labels = None
depends_on = None

#: Die Tabellen des alten Kerns – in einer Anweisung gelöscht (Postgres ordnet die Fremdschlüssel).
KERN = ("voucher_entries", "voucher_quotes", "voucher_lines", "captures", "order_units",
        "order_lines", "process_steps", "vouchers", "instance_units", "instances",
        "article_process_steps", "orders", "articles")


def _guard_production() -> str:
    """Auf Produktion: abbrechen, wenn eine Kern-Tabelle eine Zeile hat (dann bleibt E1 live)."""
    if os.environ.get("APP_ENV", "production") != "production":
        return ""
    checks = " ".join(
        f"IF to_regclass('public.{t}') IS NOT NULL AND EXISTS (SELECT 1 FROM {t}) THEN "
        f"RAISE EXCEPTION 'Kern-Tabelle «{t}» hat Zeilen – Drop abgebrochen (Bauplan E2, 216).'; "
        f"END IF;" for t in KERN)
    return f"DO $g$ BEGIN {checks} END $g$;"


def upgrade() -> None:
    op.execute(_guard_production() + f"""
DROP VIEW IF EXISTS process_log;
DROP TABLE IF EXISTS {", ".join(KERN)};
DROP FUNCTION IF EXISTS instance_units_terminal_guard();
DROP FUNCTION IF EXISTS log_process(jsonb);
DROP INDEX IF EXISTS ix_log_process_unit;
DROP INDEX IF EXISTS ix_log_process_step;

DELETE FROM task_focus WHERE task_key ~ '^(step|pay|loop):';

UPDATE objects SET object_type = object_type || '_alt'
 WHERE object_type IN ('article', 'order', 'instance');

UPDATE user_profiles SET competences = ARRAY(
  SELECT DISTINCT CASE c WHEN 'Kommunizieren' THEN 'Büro' WHEN 'Verrechnen' THEN 'Büro'
                         WHEN 'Bewegen' THEN 'Lager' ELSE c END
    FROM unnest(competences) AS c WHERE c <> 'Prüfen')
 WHERE competences && ARRAY['Kommunizieren', 'Verrechnen', 'Bewegen', 'Prüfen']::text[];

UPDATE user_profiles SET competences = array_append(competences, 'Konstruieren')
 WHERE role = 'admin' AND NOT ('Konstruieren' = ANY (competences));
""")


def downgrade() -> None:
    raise RuntimeError("216 lässt sich nicht zurückdrehen – Rückfall ist die Revision von E1 (Bauplan §7.3).")
