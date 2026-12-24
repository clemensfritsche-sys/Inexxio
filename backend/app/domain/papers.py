"""**Die Wörter und Sätze der Papiere, die Geld fordern oder mindern** – was auf dem Papier und in seiner
Mail steht. Nur Text: gerechnet wird in ``domain/money``, das ihn dort einsetzt, wo etwas zu nennen ist.
"""

#: Das grosse Wort jeder Rechnung (``money.paper_title``).
INVOICE_NOUN = "Rechnung"

#: Der letzte Satz der Mails, die eine Frage offenlassen (Inhaber 10.12.2026: nahbar, wie man selbst schreibt).
UNCLEAR = "Ist noch etwas unklar, melden Sie sich jederzeit gerne."

#: Der Satz der Mail einer Gutschrift; ``{rest}`` je nach Saldo danach (``money.credit_lead``).
CREDIT_LEAD = ("Gerne schicken wir Ihnen die Gutschrift über {amount} zu unserer Rechnung {invoice}.{rest}\n\n"
               + UNCLEAR)
#: Der Satz der Mail eines Storno, ohne Grund (der bleibt intern); ``{papers}`` nennt, was beiliegt
#: (``money.storno_lead``).
STORNO_LEAD = "Wie besprochen haben wir den Auftrag storniert. {papers}.\n\n" + UNCLEAR

#: Der Satz der Mail einer ersetzten Rechnung (``money.replace_lead``) – ``{credit}``: die Gutschrift liegt bei, ``{rest}``: was
#: noch zu bezahlen ist.
REPLACE_LEAD = ("Gerne schicken wir Ihnen unsere Rechnung neu. Sie ersetzt die Rechnung {invoice} vom {day}.{credit}{rest}\n\n"
                + UNCLEAR)

#: Die Rechnung über null ins Ausland (``money.paper_word``): ihr Wort, der Satz ihrer Mail und wie ihr Total heisst.
PROFORMA_WORD = "Proforma-Rechnung"
PROFORMA_LEAD = "Gerne schicken wir Ihnen die Proforma-Rechnung für den Zoll. Bezahlen müssen Sie nichts."
PROFORMA_TOTAL = "Wert für Zollzwecke"

#: Die drei Mahnstufen; nichts geht von selbst.
REMIND_LEVELS: tuple[str, ...] = ("Zahlungserinnerung", "2. Mahnung", "Letzte Mahnung")
#: Der Satz einer Mahnung je Stufe – derselbe auf dem Papier und in der Mail (``{invoice}`` · ``{amount}`` ·
#: ``{due}``, eingesetzt von ``services/reminders.lead``; «10 Tage» = ``money.REMIND_DAYS``).
REMINDER_LEADS: tuple[str, ...] = (
    "Kann passieren: Unsere Rechnung {invoice} über {amount} war am {due} fällig und ist noch offen. "
    "Wären Sie so nett, sie in den nächsten 10 Tagen zu bezahlen?",
    "Unsere Rechnung {invoice} über {amount} ist leider immer noch offen. Bitte bezahlen Sie sie in den "
    "nächsten 10 Tagen.\n\nGibt es ein Problem? Dann rufen Sie uns gerne an.",
    "Unsere Rechnung {invoice} über {amount} ist trotz zwei Mahnungen noch offen. Bitte bezahlen Sie sie "
    "in den nächsten 10 Tagen, sonst müssen wir die Betreibung einleiten.\n\nRufen Sie uns an, dann "
    "finden wir eine Lösung.",
)
