"""►►► **Das Log – wie es geschrieben wird, steht in der Datenbank.** ◄◄◄

Fachschicht ohne Datenbank-Zugriff: hier stehen die Regeln, aus denen der Start
(``main._sync_database_rules``) die Funktionen und Trigger **bei jedem Lauf** neu schreibt –
dieselbe Bauart wie ``append_only_sql`` (unten).

* ``log_actor()`` – **wer handelt**, aus der Transaktion (``SET LOCAL inexxio.actor``, gesetzt
  an EINER Stelle: ``services/log.act``). Fehlt er, scheitert das Schreiben – lieber laut als
  ohne Spur.
* ``log_row()`` – der Trigger an **jeder** Tabelle (``OBJECT`` sagt, an welchem Datensatz eine
  Zeile hängt). Nur Geändertes, ``updated_at`` zählt nicht; Geheimes und Binäres steht nie
  im Klartext da; ein langer Wert (``LONG_VALUE``) nur als Prüfsumme (``log_shorten``).
* ``log_event(…)`` – ein fachliches Ereignis, das keine Zeile ändert, in derselben
  Transaktion.
* ``log_immutable()`` – ``UPDATE``, ``DELETE`` und ``TRUNCATE`` auf ``log`` und ``log_seal``
  werden abgewiesen; einzige Ausnahme ist ``log_redact`` (Datenschutz), die sich selbst
  einträgt und die betroffenen Tage nennt. Sie schwärzt nie Prozess-Ereignisse (``process.*`` des
  früheren Kerns tragen keine Personendaten, nur Nummern und Zustände). Die Sperre ist eine Regel gegen Versehen, keine gegen jemanden mit Zugang zur
  Datenbank (derselbe Benutzer): dagegen steht das Siegel.
* ``log_seal_due()`` / ``log_verify()`` – je abgeschlossenem Tag eine Prüfsumme, verkettet
  mit der des Vortags.
"""

from . import payroll as _payroll

#: Wer handelt.
KINDS = ("person", "ai", "system", "external")
#: Woher eine Handlung kommt.
SOURCES = ("ui", "capture", "handgriff", "web", "link", "webhook", "login", "probe", "job", "start",
           "migration", "mcp", "test")

#: Diese Spaltennamen stehen nie im Klartext im Log (Zugangs-Token, Schlüssel, Challenges).
#: Binäre Spalten (Dateien, Schlüssel) kommen von selbst dazu (``main``, aus den Modellen).
SECRET_COLUMNS = frozenset({"token", "challenge", "public_key", "credential_id"})

#: ►►► **Geheime Spalten je Tabelle** (Lohn-Bauplan §6.8) – was nur dort geheim ist, wo es steht:
#:    Lohn, Personalangaben (AHV-Nr., IBAN, Kinder …), Sätze der Gesellschaft. Im Log «[geheim]».
#:    Vereinigt mit ``SECRET_COLUMNS`` und dem Binären in ``main._log_secrets``; ein Wächter
#:    (``tests/test_lohn_d1.py``) verlangt, dass jede Spalte hier eine Spalte des Modells ist. ◄◄◄
SECRET_BY_TABLE: dict[str, tuple[str, ...]] = {
    "staff_facts": ("value",),
    # Was in einer Nachricht steht, sieht nur, wer sie sehen darf – das Log kennt kein Schloss. Die gebaute Mail
    # (``html``) steht ohnehin nur als Prüfsumme da (``LONG_VALUE``) – sie belegt, was hinausging.
    "messages": ("subject", "topic", "body", "quote"),
    "mail_senders": ("address",),       # wem jemand persönlich schreibt, geht niemanden etwas an
    "pay_rates": ("rates",),
    "wage_slips": ("slip", "checksum"),
    "pay_lines": ("amount", "reason", "vat"),
    "pay_akontos": ("amount",),
    "vat_entries": ("amount", "reason"),
    "vat_releases": ("payable", "data"),
    "bank_statements": ("opening", "closing"), "bank_lines": ("amount", "party", "reference", "text"),
    "bank_explanations": ("note",), "takeovers": ("seller", "price", "assets", "goods", "claims", "goodwill", "debts"),
    "ledger_moves": ("debit", "credit", "amount", "reason"), "ledger_posts": ("account", "chf", "text"),
    "year_entries": ("amount", "debit", "credit", "reason", "data"),
    # E14: Kosten sieht nur der Admin.
    "piece_assets": ("value", "opening"), "asset_bookings": ("depreciation", "retired"),
    # Alles, was nicht reine Zeiterfassung ist (Wochenstunden, Tage, Ferien, Gesellschaft).
    "time_contracts": _payroll.CONTRACT_COLUMNS,
}

#: ►►► **Was nie geändert und nie gelöscht wird – die eine Liste** (Lohn-Bauplan §6.8). ◄◄◄
#:    Eine Korrektur ist eine neue Zeile (``replaces_id``); je Tabelle ein Trigger
#:    (``append_only_sql``), geschrieben bei jedem Start.
APPEND_ONLY = ("time_entries", "time_contracts", "staff_facts", "pay_rates", "wage_slips",
               "pay_lines", "pay_akontos",
               # Neubau E2: Fassung (R19), Geldereignis (R60, L7), Periode (R66)
               "versions", "money_events", "money_lines", "periods",
               # Neubau E4: Offerte und Zusage (eine Zusage wird nicht zurückgenommen)
               "offers", "acceptances",
               # E5 Runde 2 (D5): die Ablehnung einer Offerte
               "offer_rejections",
               # Der Widerruf einer Zusage (Richtlinie 2011/83/EU Art. 11a)
               "withdrawals",
               # Neubau E5a: Gutschrift je Position, Storno (kein Zurück), Mahnung
               "credit_lines", "cancellations", "reminders", "reminder_pauses",
               # Neubau E5b-1: der Kurs je Währung und Monat (eine Korrektur ist eine neue Zeile)
               "fx_rates",
               # Neubau E8: die Bestätigung einer Artikel-Fassung durch die zweite Person (R22, T9)
               "version_confirmations",
               # Neubau E9: das Stück, sein Ort, seine Sperre (R6, R7, R13) – Tatsachen, nie geändert
               "pieces", "piece_moves", "piece_marks", "piece_owners", "recall_notes",
               # Neubau E10a: was an einem Schritt geschah (R29, R36) und jedes «Nehmen» (R50)
               "step_facts", "task_takes",
               # Neubau E11: die Antworten auf Prüfpunkte (R30) und die Abweichungen mit ihren Entscheiden (R38)
               "check_answers", "order_deviations",
               # Neubau E12: was ein «erledigt» genommen hat – Material verbraucht, Betriebsmittel belegt (R11, R18)
               "step_uses",
               # Neubau E13: der Schluss je Stück (R41) – Zurücknehmen ist eine neue Zeile
               "order_finishes",
               # Neubau E14: der Termin eines Schritts (R52) und der Ausbau (W15)
               "step_dates", "piece_removals", "piece_assets", "asset_bookings",
               # Neubau E15: die Wiederholung eines Auftrags (R74, R76)
               "order_loops",
               # Buchhaltung 1a · 1b: was in der MWST-Abrechnung von Hand dazukommt, und jede Freigabe
               "vat_entries", "vat_releases",
               # Buchhaltung 2a: der Auszug der Bank und jede seiner Zeilen
               "bank_statements", "bank_lines",
               # Buchhaltung 2b: was eine Zeile ist, und der Kauf des Betriebs
               "bank_explanations", "takeovers",
               # Buchhaltung 3a · 3b: die Umbuchung, der festgeschriebene Monat und seine Buchungen
               "ledger_moves", "ledger_closings", "ledger_posts", "year_entries",
               # Konformität: die Antworten in der Mappe eines Stücks
               "conformity_entries")

#: ►► **Was an einer solchen Zeile doch änderbar ist** – ein Name ist keine Tatsache (Punkt 6), und die Belegzeile kommt oft
#:    erst nach der Ware (``pieces.set_line``). ``updated_at`` läuft mit; jede Änderung steht im Log. Löschen geht auch hier nie. ◄◄
CHANGEABLE = {"pieces": ("designation", "voucher_line_id", "updated_at")}


def append_only_sql() -> str:
    """►►► **Eine Zeile wird nie geändert und nie gelöscht – das steht in der Datenbank.** ◄◄◄

    Der Schutz sitzt **unter** jeder
    Anwendung (Reparaturskript, Migration, ein ``UPDATE`` von Hand). Eine Korrektur ist eine
    neue Zeile, die die alte ersetzt. Idempotent (``_trigger``); ohne Tabelle nichts."""
    parts = [
        "CREATE OR REPLACE FUNCTION append_only() RETURNS trigger AS $fn$ "
        # Nur die Spalten aus ``CHANGEABLE`` haben sich geändert (die Argumente des Triggers)
        "BEGIN IF TG_OP = 'UPDATE' AND TG_NARGS > 0 AND to_jsonb(OLD) - TG_ARGV = to_jsonb(NEW) - TG_ARGV THEN "
        "RETURN NEW; END IF; RAISE EXCEPTION '«%» wird nie geändert oder gelöscht – "
        "eine Korrektur ist eine neue Zeile.', TG_TABLE_NAME USING ERRCODE = 'check_violation'; "
        "END; $fn$ LANGUAGE plpgsql;",
    ]
    for table in APPEND_ONLY:
        free = ", ".join(_literal(c) for c in CHANGEABLE.get(table, ()))
        parts.append(_if_there(table, _trigger(
            f"trg_{table}_append_only", "BEFORE DELETE OR UPDATE", table, f"ROW EXECUTE FUNCTION append_only({free})")))
    # Die frühere Funktion der Zeiterfassung trägt keinen Trigger mehr.
    parts.append("DROP FUNCTION IF EXISTS time_append_only();")
    return "DO $guard$ BEGIN EXECUTE $q$" + parts[0] + "$q$; " + " ".join(parts[1:]) + \
        " END $guard$;"


def _trigger(name: str, when: str, table: str, what: str) -> str:
    """►►► **Ein Trigger wird nur geschrieben, wenn er nicht genau so dasteht.** ◄◄◄ Ihn zu schreiben sperrt die Tabelle:
    der Start hielte jeden an, der sie ändern will, solange irgendeine offene Transaktion sie geändert hat. Verglichen
    wird, was die Datenbank selbst über ihn sagt (``pg_get_triggerdef``, eingeschaltet), nie ein Merker: ein fehlender,
    veränderter oder abgeschalteter Trigger wird immer geheilt. Darum stehen Anlass und Tabelle in der Schreibweise von
    PostgreSQL (``DELETE OR UPDATE``, ``public.``); wiche sie ab, würde bei jedem Start neu geschrieben. ``OR REPLACE``
    statt weg und neu: so liest jeder weiter, während er geschrieben wird."""
    body = f"TRIGGER {name} {when} ON public.{table} FOR EACH {what}"
    return (f"IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid = to_regclass('public.{table}') "
            f"AND tgname = '{name}' AND tgenabled = 'O' AND pg_get_triggerdef(oid) = {_literal('CREATE ' + body)}) THEN "
            f"CREATE OR REPLACE {body}; END IF;")


def _if_there(table: str, sql: str) -> str:
    """Nur, wo die Tabelle steht (Befund 6): nach einem Drop startet die Revision davor trotzdem – der Rückfallweg
    bleibt offen."""
    return f"IF to_regclass('public.{table}') IS NOT NULL THEN {sql} END IF;"


#: Tabellen ohne Zeilen-Trigger – mit Grund.
EXEMPT = {
    "log": "das Log selbst (unveränderlich, eigener Trigger)",
    "log_seal": "die Siegel des Logs (unveränderlich, eigener Trigger)",
    "ai_memory": "Bedeutungs-Zahlen (Notizen, Dokumente) – eine Ableitung (``memory``)",
    "site_hits": ("die Website-Statistik – Aufrufe ohne IP und ohne Datensatz, viele je Tag "
                  "(``site_stats``)"),
    "site_salts": "der Schlüssel eines Tages der Website-Statistik – geheim, nach dem Tag gelöscht",
    "auto_mails": "Zähler der automatischen Mails je Adresse (nur eine Prüfsumme) – nach einem Tag gelöscht (``auto_mail``)",
}


def _own(column: str) -> str:
    """Die Zeile trägt die Objektnummer selbst."""
    return f"SELECT ($1->>'{column}')::bigint"


def _via(fk: str, table: str, key: str = "id", number: str = "object_id") -> str:
    """Die Objektnummer steht an der Zeile, auf die ``fk`` zeigt."""
    return f"SELECT {number} FROM {table} WHERE {key} = ($1->>'{fk}')::bigint"


#: ►► **An welchem Ding hängt eine Zeile** – eine Abfrage je Tabelle, ``$1`` ist die Zeile
#:    als ``jsonb``. ``None``: die Zeile hängt an keinem Ding (der Datei-Korb).
#:    Jede Tabelle steht hier oder in ``EXEMPT`` – sonst startet der Dienst nicht
#:    (``triggers_sql``), und ein Wächter sagt es vorher (``tests/test_log.py``).
OBJECT: dict[str, str | None] = {
    "addresses": _via("owner_id", "user_profiles"),
    "attachments": None,
    # Der Kurs gilt für alle Gesellschaften – er hängt an keinem Ding.
    "fx_rates": None,
    "company_settings": _own("object_id"),
    "company_territories": _via("company_id", "company_settings"),
    "document_refs": _via("document_id", "documents"),
    "document_signatures": _via("document_id", "documents"),
    "documents": _own("object_id"),
    "holidays": _own("company_object_id"),
    # Das Postfach gehört, wessen Kanal es ist (``c`` Gesellschaft, ``u`` Person), nicht wer es verbunden hat.
    "mail_senders": ("SELECT CASE WHEN $1->>'channel' ~ '^[cu][0-9]+$' "
                     "THEN substr($1->>'channel', 2)::bigint END"),
    "mailboxes": ("SELECT CASE WHEN $1->>'channel' ~ '^[cu][0-9]+$' "
                  "THEN substr($1->>'channel', 2)::bigint END"),
    "mail_links": _via("message_id", "messages", number="sender_object_id"),
    "message_copies": None,         # wo eine Mail in Gmail liegt – die Nachricht selbst steht schon da
    "message_parties": _own("object_id"),
    "messages": _own("sender_object_id"),
    "newsletter_consents": _own("person_object_id"),
    "objects": _own("object_id"),
    "pay_rates": _own("company_object_id"),
    "staff_facts": _own("person_object_id"),
    "wage_slips": _own("person_object_id"),
    "pay_lines": _own("person_object_id"),
    "pay_akontos": _own("company_object_id"),
    "vat_entries": _own("company_object_id"),
    "vat_releases": _own("company_object_id"),
    "bank_accounts": _own("company_object_id"),
    "logins": _own("company_object_id"),
    "bank_statements": _via("account_id", "bank_accounts", number="company_object_id"),
    "bank_lines": ("SELECT a.company_object_id FROM bank_statements s JOIN bank_accounts a ON a.id = s.account_id "
                   "WHERE s.id = ($1->>'statement_id')::bigint"),
    "bank_explanations": _own("company_object_id"),
    "takeovers": _own("company_object_id"),
    "ledger_moves": _own("company_object_id"),
    "ledger_closings": _own("company_object_id"),
    "ledger_posts": _via("closing_id", "ledger_closings", number="company_object_id"),
    "year_entries": _own("company_object_id"),
    "time_contracts": _own("person_object_id"),
    "time_entries": _own("person_object_id"),
    "task_focus": _own("person_object_id"),
    "user_profiles": _own("object_id"),
    "webauthn_challenges": _via("user_id", "user_profiles"),
    "webauthn_credentials": _via("user_id", "user_profiles"),
    # Neubau E2 (Migration 217): Vorlage, Fassung, Auftrag, Beleg, Geldereignis, Periode.
    "templates": _own("object_id"),
    "versions": _own("thing_object_id"),
    "articles": _own("object_id"),
    "article_sales": _own("article_object_id"),
    # Bis zur Zahlung hängt der Bestellzettel am Artikel, danach an seinem Auftrag.
    "web_orders": ("SELECT COALESCE((SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint), "
                   "($1->>'article_object_id')::bigint)"),
    "version_confirmations": ("SELECT thing_object_id FROM versions WHERE id = ($1->>'version_id')::bigint"),
    "orders": _own("object_id"),
    "pieces": _own("object_id"),
    "piece_moves": "SELECT object_id FROM pieces WHERE id = ($1->>'piece_id')::bigint",
    "conformity_entries": "SELECT object_id FROM pieces WHERE id = ($1->>'piece_id')::bigint",
    "piece_marks": "SELECT object_id FROM pieces WHERE id = ($1->>'piece_id')::bigint",
    "recall_notes": ("SELECT coalesce(($1->>'article_object_id')::bigint, (SELECT p.object_id FROM pieces p JOIN piece_marks m "
                     "ON m.piece_id = p.id WHERE m.id = ($1->>'mark_id')::bigint))"),
    "piece_owners": "SELECT object_id FROM pieces WHERE id = ($1->>'piece_id')::bigint",
    "order_pieces": "SELECT object_id FROM pieces WHERE id = ($1->>'piece_id')::bigint",
    # Neubau E10a (Migration 235): der Schritt steht am Auftrag, das «Nehmen» an der Person.
    "step_facts": "SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint",
    "task_takes": _own("person_object_id"),
    # Neubau E11 (Migration 237): Prüfung und Abweichung stehen am Auftrag.
    "check_answers": "SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint",
    "order_deviations": "SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint",
    "step_uses": "SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint",
    "order_finishes": "SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint",
    "step_dates": "SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint",
    "order_loops": "SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint",
    "piece_assets": "SELECT object_id FROM pieces WHERE id = ($1->>'piece_id')::bigint",
    "asset_bookings": "SELECT object_id FROM pieces WHERE id = ($1->>'piece_id')::bigint",
    "piece_removals": "SELECT object_id FROM pieces WHERE id = ($1->>'carrier_id')::bigint",
    "voucher_line_pieces": "SELECT object_id FROM pieces WHERE id = ($1->>'piece_id')::bigint",
    # Der Beleg hängt an seinem Ort: am Auftrag, sonst an der Gesellschaft (R58).
    "vouchers": ("SELECT COALESCE((SELECT object_id FROM orders WHERE id = ($1->>'order_id')::bigint), "
                 "($1->>'company_object_id')::bigint)"),
    "voucher_lines": ("SELECT COALESCE(o.object_id, v.company_object_id) FROM vouchers v "
                      "LEFT JOIN orders o ON o.id = v.order_id WHERE v.id = ($1->>'voucher_id')::bigint"),
    "money_events": ("SELECT COALESCE((SELECT COALESCE(o.object_id, v.company_object_id) FROM vouchers v "
                     "LEFT JOIN orders o ON o.id = v.order_id WHERE v.id = ($1->>'voucher_id')::bigint), "
                     "($1->>'company_object_id')::bigint)"),
    "money_lines": ("SELECT COALESCE(o.object_id, v.company_object_id, e.company_object_id) "
                    "FROM money_events e LEFT JOIN vouchers v ON v.id = e.voucher_id "
                    "LEFT JOIN orders o ON o.id = v.order_id "
                    "WHERE e.id = ($1->>'money_event_id')::bigint"),
    "periods": _own("company_object_id"),
    # Neubau E4 (Migration 219): Offerte und Zusage stehen am Ort ihres Belegs (dem Auftrag).
    "offers": ("SELECT COALESCE(o.object_id, v.company_object_id) FROM vouchers v "
               "LEFT JOIN orders o ON o.id = v.order_id WHERE v.id = ($1->>'voucher_id')::bigint"),
    "acceptances": ("SELECT COALESCE(o.object_id, v.company_object_id) FROM vouchers v "
                    "LEFT JOIN orders o ON o.id = v.order_id WHERE v.id = ($1->>'voucher_id')::bigint"),
    # E5 Runde 2 (Migration 224): die Ablehnung einer Offerte – am Ort ihres Belegs.
    "offer_rejections": ("SELECT COALESCE(o.object_id, v.company_object_id) FROM vouchers v "
                         "LEFT JOIN orders o ON o.id = v.order_id "
                         "WHERE v.id = ($1->>'voucher_id')::bigint"),
    "withdrawals": ("SELECT COALESCE(o.object_id, v.company_object_id) FROM vouchers v "
                    "LEFT JOIN orders o ON o.id = v.order_id WHERE v.id = ($1->>'voucher_id')::bigint"),
    # Neubau E5a (Migration 222): Gutschrift je Position, Storno, Mahnung – am Ort ihres Belegs.
    "credit_lines": ("SELECT COALESCE(o.object_id, v.company_object_id, e.company_object_id) "
                     "FROM money_events e LEFT JOIN vouchers v ON v.id = e.voucher_id "
                     "LEFT JOIN orders o ON o.id = v.order_id "
                     "WHERE e.id = ($1->>'money_event_id')::bigint"),
    "cancellations": ("SELECT COALESCE(o.object_id, v.company_object_id) FROM vouchers v "
                      "LEFT JOIN orders o ON o.id = v.order_id WHERE v.id = ($1->>'voucher_id')::bigint"),
    "reminders": ("SELECT COALESCE(o.object_id, v.company_object_id, e.company_object_id) "
                  "FROM money_events e LEFT JOIN vouchers v ON v.id = e.voucher_id "
                  "LEFT JOIN orders o ON o.id = v.order_id "
                  "WHERE e.id = ($1->>'money_event_id')::bigint"),
    "reminder_pauses": ("SELECT COALESCE(o.object_id, v.company_object_id, e.company_object_id) "
                        "FROM money_events e LEFT JOIN vouchers v ON v.id = e.voucher_id "
                        "LEFT JOIN orders o ON o.id = v.order_id "
                        "WHERE e.id = ($1->>'money_event_id')::bigint"),
}

#: ►►► **Die Ereignisse des Assistenten** – die eine Liste. ◄◄◄ Sie stehen nicht im Verlauf
#:    (``services/history``): sie haben ihren eigenen Ort – ein Gespräch im «+» (privat), ein
#:    Vorschlag am Datensatz («pin» gibt es nur noch in älteren Zeilen); was ein Handgriff tut, steht danach als
#:    gewöhnliche Änderung oder Notiz da. ``recording.*`` gibt es nur noch in älteren Zeilen (privat wie
#:    das Gespräch; heute hinterlässt ein Diktat nur seinen ``ai.call``).
EVENTS_HIDDEN = frozenset({
    "talk", "talk.failed", "talk.stop", "handgriff", "handgriff.done", "handgriff.dropped", "handgriff.failed", "handgriff.changed", "pin",
    "mail.followed", "mail.follow_failed", "follow.start",
    "order.short",                                          # im Verlauf steht schon die Abweichung mit ihrem Grund
    "recording.start", "recording.stop", "recording.segment", "recording.segment_failed",
    "recording.done", "recording.failed", "recording.dismissed",
})

#: ►► **Ein Wort je Tabelle** – so steht eine Änderung im Verlauf (``services/history``):
#:    «Person», nicht ``user_profiles``. Nur die Tabellennamen werden übersetzt; die Feldnamen
#:    bleiben roh (``feld: alt → neu``). Jede Tabelle aus ``OBJECT`` hat hier ein Wort
#:    (``tests/test_verlauf.py``).
TABLE_WORDS: dict[str, str] = {
    "addresses": "Adresse",
    "attachments": "Datei",
    "company_settings": "Unternehmen",
    "company_territories": "Gebiet",
    "mail_links": "Link",
    "document_refs": "Referenz",
    "document_signatures": "Unterschrift",
    "documents": "Dokument",
    "holidays": "Feiertag",
    "mail_senders": "Absender",
    "mailboxes": "Postfach",
    "message_copies": "Ort in Gmail",
    "message_parties": "Beteiligte",
    "messages": "Nachricht",
    "newsletter_consents": "Einwilligung",
    "objects": "Nummer",
    "pay_rates": "Sätze",
    "staff_facts": "Personalangabe",
    "wage_slips": "Lohnabrechnung",
    "pay_lines": "Lohnzeile",
    "pay_akontos": "AHV-Akonto",
    "vat_entries": "MWST von Hand",
    "vat_releases": "MWST-Abrechnung",
    "logins": "Konto",
    "bank_accounts": "Bankkonto", "bank_statements": "Kontoauszug", "bank_lines": "Bankzeile",
    "bank_explanations": "Bankzeile erklärt", "takeovers": "Kauf des Betriebs",
    "ledger_moves": "Umbuchung", "ledger_closings": "Monat festgeschrieben", "ledger_posts": "Buchung",
    "year_entries": "Jahresabschluss",
    "time_contracts": "Vertrag",
    "time_entries": "Zeiteintrag",
    "templates": "Vorlage",
    "versions": "Fassung",
    "articles": "Artikel",
    "article_sales": "Verkauf",
    "web_orders": "Bestellung der Website",
    "version_confirmations": "Bestätigung einer Fassung",
    "orders": "Auftrag",
    "pieces": "Stück",
    "piece_moves": "Ort eines Stücks",
    "conformity_entries": "Mappe zur Konformität",
    "piece_marks": "Zustand eines Stücks",
    "recall_notes": "Rückruf",
    "piece_owners": "Besitzer eines Stücks",
    "order_pieces": "Stück im Auftrag",
    "step_facts": "Schritt",
    "task_takes": "Aufgabe genommen",
    "check_answers": "Prüfung",
    "order_deviations": "Abweichung",
    "step_uses": "Entnahme",
    "order_finishes": "Schluss",
    "step_dates": "Termin", "order_loops": "Wiederholung",
    "piece_removals": "Ausbau", "piece_assets": "Anlage", "asset_bookings": "Abschreibung",
    "voucher_line_pieces": "Stück an einer Position",
    "vouchers": "Beleg",
    "voucher_lines": "Position",
    "money_events": "Geldereignis",
    "money_lines": "Betrag je Steuercode",
    "periods": "Periode",
    "offers": "Offerte",
    "acceptances": "Zusage",
    "offer_rejections": "Ablehnung",
    "withdrawals": "Widerruf",
    "credit_lines": "Gutschrift je Position",
    "cancellations": "Storno",
    "reminders": "Mahnung",
    "reminder_pauses": "Nicht mahnen bis",
    "fx_rates": "Kurs",
    "task_focus": "Aufgabe",
    "user_profiles": "Person",
    "webauthn_challenges": "Passkey-Anfrage",
    "webauthn_credentials": "Passkey",
}

ROW_TRIGGER = "trg_log_row"
IMMUTABLE_TRIGGER = "trg_log_immutable"
IMMUTABLE_TRUNCATE = "trg_log_no_truncate"
#: Ab dieser Länge (Zeichen) steht ein Wert im Log als Prüfsumme ``{"sha256", "len"}`` statt als
#: Inhalt – er liegt unveränderlich in seiner Zeile; doppelt wüchse das Log mit jeder Mail.
LONG_VALUE = 2000
#: Der Siegel-Lauf: einer zur Zeit, die anderen gehen weiter, statt zu warten.
from ..core.locks import SEAL as SEAL_LOCK  # noqa: E402 – die Liste der Sperren


def missing(tables: list[str]) -> list[str]:
    """Tabellen, die weder ``OBJECT`` noch ``EXEMPT`` kennt."""
    return sorted(t for t in tables if t not in OBJECT and t not in EXEMPT)


def _literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


FUNCTIONS_SQL = r"""
CREATE OR REPLACE FUNCTION log_actor() RETURNS jsonb LANGUAGE plpgsql STABLE AS $fn$
DECLARE a text := current_setting('inexxio.actor', true);
BEGIN
  IF a IS NULL OR a = '' THEN
    RAISE EXCEPTION 'Log: niemand handelt – jede Änderung braucht einen Handelnden '
      '(services/log.act).' USING ERRCODE = 'insufficient_privilege';
  END IF;
  RETURN a::jsonb;
END;
$fn$;

CREATE OR REPLACE FUNCTION log_shorten(v jsonb) RETURNS jsonb LANGUAGE sql IMMUTABLE AS $fn$
  SELECT CASE
    WHEN v IS NULL OR jsonb_typeof(v) = 'null' THEN v
    WHEN jsonb_typeof(v) = 'string' AND length(v #>> '{}') > __LONG__ THEN
      jsonb_build_object('sha256', encode(sha256(convert_to(v #>> '{}', 'UTF8')), 'hex'),
                         'len', length(v #>> '{}'))
    WHEN jsonb_typeof(v) IN ('object', 'array') AND length(v::text) > __LONG__ THEN
      jsonb_build_object('sha256', encode(sha256(convert_to(v::text, 'UTF8')), 'hex'),
                         'len', length(v::text))
    ELSE v
  END;
$fn$;

CREATE OR REPLACE FUNCTION log_row() RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
  a jsonb := log_actor();
  r jsonb;
  o jsonb;
  ch jsonb;
  act text;
  oid bigint;
  k text;
  secrets text[] := TG_ARGV[1]::text[];
BEGIN
  IF TG_OP = 'DELETE' THEN
    r := to_jsonb(OLD); act := 'delete'; ch := r - 'updated_at';
  ELSIF TG_OP = 'INSERT' THEN
    r := to_jsonb(NEW); act := 'insert'; ch := r - 'updated_at';
  ELSE
    r := to_jsonb(NEW); o := to_jsonb(OLD);
    SELECT jsonb_object_agg(e.key, jsonb_build_array(o -> e.key, e.value)) INTO ch
      FROM jsonb_each(r) e
     WHERE e.key <> 'updated_at' AND (o -> e.key) IS DISTINCT FROM e.value;
    IF ch IS NULL THEN
      RETURN NULL;                                  -- nur der Zeitstempel: keine Handlung
    END IF;
    act := CASE WHEN (o ->> 'is_active') = 'true' AND (r ->> 'is_active') = 'false'
                THEN 'delete' ELSE 'update' END;
  END IF;
  IF secrets IS NOT NULL THEN
    FOREACH k IN ARRAY secrets LOOP
      IF ch ? k THEN
        ch := jsonb_set(ch, ARRAY[k], CASE WHEN TG_OP = 'UPDATE'
                                           THEN '["[geheim]", "[geheim]"]'::jsonb
                                           ELSE '"[geheim]"'::jsonb END);
      END IF;
    END LOOP;
  END IF;
  -- Ein langer Wert (Mail-HTML, Dokumenttext …) steht nur als Prüfsumme da: er liegt schon
  -- unveränderlich in seiner Zeile, und doppelt gespeichert wüchse das Log mit jeder Mail.
  SELECT jsonb_object_agg(e.key, CASE WHEN TG_OP = 'UPDATE'
                                      THEN jsonb_build_array(log_shorten(e.value -> 0),
                                                             log_shorten(e.value -> 1))
                                      ELSE log_shorten(e.value) END)
    INTO ch FROM jsonb_each(ch) e;
  IF TG_ARGV[0] <> '' THEN
    EXECUTE TG_ARGV[0] INTO oid USING r;
  END IF;
  INSERT INTO log (actor_kind, actor_id, source, request_id, object_id, table_name, row_key,
                   action, changes)
  VALUES (a ->> 'kind', (a ->> 'id')::bigint, a ->> 'source', (a ->> 'request')::uuid, oid,
          TG_TABLE_NAME, coalesce(r ->> 'id', r ->> 'object_id'), act, ch);
  RETURN NULL;
END;
$fn$;

CREATE OR REPLACE FUNCTION log_event(p_event text, p_object bigint, p_payload jsonb,
                                     p_table text DEFAULT NULL, p_row text DEFAULT NULL,
                                     p_kind text DEFAULT NULL, p_actor bigint DEFAULT NULL)
RETURNS bigint LANGUAGE plpgsql AS $fn$
DECLARE
  a jsonb := log_actor();
  new_id bigint;
BEGIN
  INSERT INTO log (actor_kind, actor_id, source, request_id, object_id, table_name, row_key,
                   action, event, payload)
  VALUES (coalesce(p_kind, a ->> 'kind'),
          CASE WHEN p_kind IS NULL THEN (a ->> 'id')::bigint ELSE p_actor END,
          a ->> 'source', (a ->> 'request')::uuid, p_object, p_table, p_row, 'event', p_event,
          p_payload)
  RETURNING id INTO new_id;
  RETURN new_id;
END;
$fn$;

CREATE OR REPLACE FUNCTION log_immutable() RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
  IF TG_TABLE_NAME = 'log' AND TG_OP = 'UPDATE'
     AND current_setting('inexxio.redacting', true) = 'on' THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'Log: % wird nie geändert oder gelöscht – eine Korrektur ist ein neuer '
    'Eintrag.', TG_TABLE_NAME USING ERRCODE = 'check_violation';
END;
$fn$;

CREATE OR REPLACE FUNCTION log_redact(p_object bigint, p_reason text) RETURNS bigint
LANGUAGE plpgsql AS $fn$
DECLARE
  n bigint;
  days jsonb;
BEGIN
  PERFORM log_actor();
  SELECT coalesce(jsonb_agg(DISTINCT (at AT TIME ZONE 'UTC')::date), '[]'::jsonb) INTO days
    FROM log WHERE object_id = p_object AND coalesce(event, '') NOT LIKE 'process.%'
     AND event IS DISTINCT FROM 'log.redacted';
  PERFORM set_config('inexxio.redacting', 'on', true);
  UPDATE log
     SET changes = CASE WHEN changes IS NULL THEN NULL ELSE '{"geschwärzt": true}'::jsonb END,
         payload = CASE WHEN payload IS NULL THEN NULL ELSE '{"geschwärzt": true}'::jsonb END
   WHERE object_id = p_object AND coalesce(event, '') NOT LIKE 'process.%'
     AND event IS DISTINCT FROM 'log.redacted';
  GET DIAGNOSTICS n = ROW_COUNT;
  PERFORM set_config('inexxio.redacting', 'off', true);
  PERFORM log_event('log.redacted', p_object,
                    jsonb_build_object('entries', n, 'days', days, 'reason', p_reason));
  RETURN n;
END;
$fn$;

CREATE OR REPLACE FUNCTION log_digest(p_day date) RETURNS TABLE(n bigint, first_id bigint,
                                                               last_id bigint, digest text)
LANGUAGE sql STABLE AS $fn$
  SELECT count(*), min(id), max(id),
         encode(sha256(convert_to(coalesce(string_agg(jsonb_build_array(id,
           (extract(epoch FROM at) * 1000000)::bigint, actor_kind, actor_id, source,
           request_id, object_id, table_name, row_key, action, event, changes,
           payload)::text, E'\n' ORDER BY id), ''), 'UTF8')), 'hex')
    FROM log
   WHERE at >= p_day::timestamp AT TIME ZONE 'UTC'
     AND at < (p_day + 1)::timestamp AT TIME ZONE 'UTC';
$fn$;

CREATE OR REPLACE FUNCTION log_seal_due() RETURNS integer LANGUAGE plpgsql AS $fn$
DECLARE
  last_day date;
  upto date := ((now() AT TIME ZONE 'UTC') - interval '6 hours')::date - 1;
  d date;
  prev text;
  rec record;
  done integer := 0;
BEGIN
  IF NOT pg_try_advisory_xact_lock(__SEAL_LOCK__) THEN
    RETURN 0;
  END IF;
  SELECT day, hash INTO last_day, prev FROM log_seal ORDER BY day DESC LIMIT 1;
  IF last_day IS NULL THEN
    SELECT (min(at) AT TIME ZONE 'UTC')::date - 1 INTO last_day FROM log;
    IF last_day IS NULL THEN
      RETURN 0;
    END IF;
    prev := '';
  END IF;
  d := last_day + 1;
  WHILE d <= upto LOOP
    SELECT * INTO rec FROM log_digest(d);
    prev := encode(sha256(convert_to(prev || rec.digest, 'UTF8')), 'hex');
    INSERT INTO log_seal (day, first_id, last_id, entries, hash)
    VALUES (d, rec.first_id, rec.last_id, rec.n, prev);
    done := done + 1;
    d := d + 1;
  END LOOP;
  RETURN done;
END;
$fn$;

-- Die Form ohne Spanne (bis Dezember 2026) weicht, sonst wäre der Aufruf ohne Angabe zweideutig.
DROP FUNCTION IF EXISTS log_verify();
CREATE OR REPLACE FUNCTION log_verify(p_from date DEFAULT NULL, p_to date DEFAULT NULL)
RETURNS TABLE(day date, ok boolean, redacted boolean)
LANGUAGE plpgsql STABLE AS $fn$
DECLARE
  s record;
  prev text := coalesce((SELECT hash FROM log_seal WHERE log_seal.day < p_from ORDER BY log_seal.day DESC LIMIT 1), '');
  rec record;
BEGIN
  FOR s IN SELECT * FROM log_seal WHERE (p_from IS NULL OR log_seal.day >= p_from)
             AND (p_to IS NULL OR log_seal.day <= p_to) ORDER BY log_seal.day LOOP
    SELECT * INTO rec FROM log_digest(s.day);
    day := s.day;
    ok := encode(sha256(convert_to(prev || rec.digest, 'UTF8')), 'hex') = s.hash;
    redacted := EXISTS (SELECT 1 FROM log l WHERE l.event = 'log.redacted'
                         AND l.payload -> 'days' ? s.day::text);
    prev := s.hash;
    RETURN NEXT;
  END LOOP;
END;
$fn$;
""".replace("__SEAL_LOCK__", str(SEAL_LOCK)).replace("__LONG__", str(LONG_VALUE))


def _immutable_sql(table: str) -> str:
    return "\n".join((
        _trigger(IMMUTABLE_TRIGGER, "BEFORE DELETE OR UPDATE", table, "ROW EXECUTE FUNCTION log_immutable()"),
        _trigger(IMMUTABLE_TRUNCATE, "BEFORE TRUNCATE", table, "STATEMENT EXECUTE FUNCTION log_immutable()")))


def triggers_sql(secrets: dict[str, list[str]]) -> str:
    """Funktionen + je Tabelle ihr Zeilen-Trigger. ``secrets``: jede Tabelle des Modells →
    die Spalten, die nie im Klartext ins Log gehen. Idempotent; eine Tabelle ohne Eintrag in
    ``OBJECT``/``EXEMPT`` hält den Start an (lieber kein Dienst als einer ohne Spur)."""
    gap = missing(list(secrets))
    if gap:
        raise RuntimeError(f"Log: an welchem Ding hängen {', '.join(gap)}? "
                           f"(domain/log.OBJECT)")
    rows = [_immutable_sql("log"), _immutable_sql("log_seal")]
    for table in sorted(secrets):
        if table in EXEMPT:
            continue
        query = OBJECT[table] or ""
        hidden = "{" + ",".join(sorted(secrets[table])) + "}"
        rows.append(_if_there(table, _trigger(
            ROW_TRIGGER, "AFTER INSERT OR DELETE OR UPDATE", table,
            f"ROW EXECUTE FUNCTION log_row({_literal(query)}, {_literal(hidden)})")))
    return FUNCTIONS_SQL + "\nDO $rows$ BEGIN\n" + "\n".join(rows) + "\nEND $rows$;"
