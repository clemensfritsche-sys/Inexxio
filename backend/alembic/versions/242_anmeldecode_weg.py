"""Anmelde-Codes aus alten Nachrichten (Expertenrunde 22.12.2026, G13).

Der Abgleich holte einzelne eigene Mails mit einem Anmeldelink aus «Gesendet» herein – der Code stand danach im
Klartext im Verlauf. Er kommt nicht mehr herein (``mailbox.ingest`` · ``login_link.carries_code``); hier geht er aus dem
Bestand:

- ``messages``: Text, Zitat und HTML behalten alles ausser dem Code selbst (``[entfernt]`` an seiner Stelle).
- ``log``: dieselbe Ersetzung in ``changes`` und ``payload`` – auch in der Zeile, die der erste Schritt eben schrieb.
  Es ist die Schwärzung des Logs (derselbe Schalter und derselbe Eintrag ``log.redacted`` mit den Tagen wie
  ``log_redact``, das Siegel nennt den Tag als geschwärzt), aber nur an den Zeilen mit einem Code: ``log_redact``
  nähme den ganzen Verlauf der Gesellschaft mit.

Ohne Treffer geschieht nichts; ein zweiter Lauf findet nichts mehr (``[`` ist kein Zeichen eines Codes).

Revision ID: 242
Revises: 241
"""

from alembic import op

revision = "242"
down_revision = "241"
branch_labels = None
depends_on = None

#: ``oobCode=…``, auch in eine andere Adresse eingepackt (``%3D`` · ``%253D``).
CODE = "(oobCode(=|%3D|%253D))[A-Za-z0-9_-]+"

SQL = f"""
DO $do$
DECLARE
  code constant text := '{CODE}';
  gone constant text := '\\1[entfernt]';
  hits bigint[];
  hit record;
BEGIN
  UPDATE messages
     SET body = regexp_replace(body, code, gone, 'gi'),
         quote = regexp_replace(quote, code, gone, 'gi'),
         html = regexp_replace(html, code, gone, 'gi')
   WHERE body ~* code OR quote ~* code OR html ~* code;

  SELECT array_agg(id) INTO hits FROM log WHERE changes::text ~* code OR payload::text ~* code;
  IF hits IS NULL THEN
    RETURN;
  END IF;
  PERFORM set_config('inexxio.redacting', 'on', true);
  UPDATE log
     SET changes = regexp_replace(changes::text, code, gone, 'gi')::jsonb,
         payload = regexp_replace(payload::text, code, gone, 'gi')::jsonb
   WHERE id = ANY (hits);
  PERFORM set_config('inexxio.redacting', 'off', true);
  FOR hit IN SELECT object_id, count(*) AS n, jsonb_agg(DISTINCT (at AT TIME ZONE 'UTC')::date) AS days
               FROM log WHERE id = ANY (hits) GROUP BY object_id LOOP
    PERFORM log_event('log.redacted', hit.object_id,
                      jsonb_build_object('entries', hit.n, 'days', hit.days, 'reason', 'Anmelde-Code entfernt'));
  END LOOP;
END;
$do$;
"""


def upgrade() -> None:
    op.execute(SQL)


def downgrade() -> None:
    """Der Code kommt nicht zurück."""
