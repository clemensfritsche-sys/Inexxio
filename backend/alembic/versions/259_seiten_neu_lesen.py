"""Seiten, die wegen der gestörten PDF-Bibliothek als «nicht lesbar» oder leer gelten, liest der Takt neu.

Liefen zwei PDF zugleich, meldete PDFium still «nicht lesbar» oder lieferte ein leeres Bild (Dezember 2026,
``services/pdf``). Am Dokument blieb das für immer stehen. Hier fällt nur dieser Vermerk weg; Originale sind nicht
betroffen. Auch die Bedeutungs-Zahlen dieser Dokumente entstehen neu. Nur Daten: der Code davor läuft unverändert weiter.

Revision ID: 259
Revises: 258
"""

from alembic import op

revision = "259"
down_revision = "258"
branch_labels = None
depends_on = None

#: Was falsch sein kann: der Vermerk vor dem Text, oder eine Seite ohne ein Wort danach.
_EMPTY = r"\[Seite (\d+) von (\d+)\](?=\s*(\[Seite \d|$))"
_WHERE = rf"mime = 'application/pdf' AND deleted_at IS NULL AND (text LIKE '[Seiten:%' OR text ~ '{_EMPTY}')"

#: Die Bedeutungs-Zahlen gibt es nur, wo die Datenbank Vektoren kann (Migration 174).
MEMORY = f"DELETE FROM ai_memory WHERE kind = 'document' AND ref_id IN (SELECT object_id FROM documents WHERE {_WHERE})"
PAGES = ("UPDATE documents SET text = regexp_replace(regexp_replace(text, '^\\[Seiten: [^\\]]*\\]\\n', ''), "
         f"'{_EMPTY}', '[Seite \\1 von \\2: noch nicht gelesen]', 'g') WHERE {_WHERE}")


def run(bind) -> None:
    if bind.exec_driver_sql("SELECT to_regclass('ai_memory')").scalar() is not None:
        bind.exec_driver_sql(MEMORY.replace("%", "%%"))
    bind.exec_driver_sql(PAGES.replace("%", "%%"))


def upgrade() -> None:
    run(op.get_bind())


def downgrade() -> None:
    raise RuntimeError("259 lässt sich nicht zurückdrehen – Rückfall ist die Revision davor.")
