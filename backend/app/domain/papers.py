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
#: Der Satz der Mail eines Storno, ohne Grund (der bleibt intern); ``{papers}`` nennt, was online steht
#: (``money.storno_lead``).
STORNO_LEAD = "Wie besprochen haben wir den Auftrag storniert. {papers}.\n\n" + UNCLEAR
#: Die Papiere eines Storno – (Gutschriften: keine, eine, mehrere; mit Stornogebühr) → der ganze Satzteil.
STORNO_PAPERS: dict[tuple[int, bool], str] = {
    (1, False): "Die Gutschrift können Sie online ansehen",
    (2, False): "Die Gutschriften können Sie online ansehen",
    (0, True): "Die Rechnung über die Stornogebühr können Sie online ansehen",
    (1, True): "Die Gutschrift und die Rechnung über die Stornogebühr können Sie online ansehen",
    (2, True): "Die Gutschriften und die Rechnung über die Stornogebühr können Sie online ansehen",
}

#: Der Satz der Mail einer ersetzten Rechnung (``money.replace_lead``) – ``{credit}``: der Satz zur Gutschrift, ``{rest}``: was
#: noch zu bezahlen ist.
REPLACE_LEAD = ("Gerne schicken wir Ihnen unsere Rechnung neu. Sie ersetzt die Rechnung {invoice} vom {day}.{credit}{rest}\n\n"
                + UNCLEAR)

#: Die Rechnung über null ins Ausland (``money.paper_word``): ihr Wort, der Satz ihrer Mail und wie ihr Total heisst.
PROFORMA_WORD = "Proforma-Rechnung"
PROFORMA_LEAD = "Gerne schicken wir Ihnen die Proforma-Rechnung für den Zoll. Bezahlen müssen Sie nichts."
PROFORMA_TOTAL = "Wert für Zollzwecke"

#: Der erste Satz der Mail je Papier (``lib/mail-draft.PaperKind``) – die Person ändert ihn in der Eingabe. ``{name}`` ist der
#: Auftrag, ``{invoice}`` die Rechnung. Gutschrift, Storno, Ersetzen und Mahnung bringen ihren genauen Satz mit der Vorschau;
#: ihre hier gelten nur, wenn er fehlt.
MAIL_LEADS: dict[str, str] = {
    "invoice": "Gerne stelle ich Ihnen unsere Rechnung zu «{name}». Herzlichen Dank für Ihren Auftrag.",
    "offer": "Gerne sende ich Ihnen unsere Offerte zu «{name}». Sie können sie online ansehen und gleich annehmen.",
    "deposit": "Gerne stelle ich Ihnen die vereinbarte Anzahlung zu «{name}». Herzlichen Dank für Ihren Auftrag.",
    "partial": "Gerne stelle ich Ihnen unsere Teilrechnung zu «{name}». Herzlichen Dank für Ihren Auftrag.",
    "credit": "Gerne schicke ich Ihnen die Gutschrift zu unserer Rechnung {invoice}.",
    "cancel": "Wie besprochen haben wir den Auftrag «{name}» storniert. Die Papiere dazu können Sie online ansehen.",
    "replace": "Gerne schicke ich Ihnen unsere Rechnung neu. Sie ersetzt die Rechnung {invoice}.",
    "reminder": "Unsere Rechnung {invoice} ist noch offen.",
    "receipt": "Gerne schicke ich Ihnen die Quittung für Ihre Vorauszahlung zu «{name}». Herzlichen Dank.",
}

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
