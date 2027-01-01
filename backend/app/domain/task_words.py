"""►►► **Was eine Aufgabe heisst** – die EINE Wörterliste (Inhaber 23.12.2026). ◄◄◄

Je Art (der Anfang ihres Schlüssels, ``services/tasks.Task.key``) ein Wort für eine und eines für mehrere; hängt es an der
Stufe, steht die Stufe dabei (``money-next:offer``). Liste, «Jetzt» und die Kachel «Zu tun» lesen alle nur ``word``.
Ein Schritt heisst wie der Schritt selbst (``name``). Rein: keine Datenbank. Wächter ``tests/test_task_words.py``.
"""

from __future__ import annotations

from typing import Optional

from .words import joined

#: Art → (eine, mehrere). Ohne zweites Wort steht bei mehreren «× …».
WORDS: dict[str, tuple[str, Optional[str]]] = {
    # Nachrichten und Dokumente
    "msg": ("Nachricht beantworten", "Nachrichten beantworten"),
    "held": ("Aussortierte Anfrage prüfen", "Aussortierte Anfragen prüfen"),
    "proposal": ("Vorschlag prüfen", "Vorschläge prüfen"),
    "unfiled": ("Dokument zuordnen", "Dokumente zuordnen"),
    "mailbox": ("Postfach neu verbinden", "Postfächer neu verbinden"),
    "legal": ("Rechtstext prüfen", "Rechtstexte prüfen"),
    "ai-cap": ("Tagesbudget der KI fast aufgebraucht", None),
    "deadline": ("Dokument erneuern", "Dokumente erneuern"),
    # Person und Zeit
    "field": ("Angabe ergänzen", "Angaben ergänzen"),
    "time": ("Zeit ergänzen", "Zeiten ergänzen"),
    "time:open": ("«Gehen» nachtragen", None),
    "time:empty": ("Zeit nachtragen", "Zeiten nachtragen"),
    "time:proof": ("Nachweis ablegen", "Nachweise ablegen"),
    "time-admin": ("Zeit richtigstellen", "Zeiten richtigstellen"),
    "holidays": ("Feiertage eintragen", None),
    # Lohn
    "pay-admin": ("Angabe zum Lohn ergänzen", "Angaben zum Lohn ergänzen"),
    "pay-contract": ("Vertrag unterschreiben lassen", "Verträge unterschreiben lassen"),
    "pay-confirm": ("Angabe bestätigen", "Angaben bestätigen"),
    "pay-expense": ("Spesen bestätigen", None),
    "pay-eo": ("EO anmelden", None),
    "pay-suva": ("Unfall melden", "Unfälle melden"),
    "pay-run": ("Löhne freigeben", "Lohnmonate freigeben"),
    "pay-file": ("Zahlungsdatei erstellen", "Zahlungsdateien erstellen"),
    "pay-order": ("Zahlungsauftrag unterschreiben", "Zahlungsaufträge unterschreiben"),
    "pay-paid": ("Löhne bei der Bank bezahlen", None),
    "pay-pk-in": ("Bei der Pensionskasse anmelden und Betrag eintragen", None),
    "pay-akonto": ("AHV-Akonto melden", "AHV-Akontos melden"),
    "pay-qst": ("Quellensteuer melden", "Quellensteuern melden"),
    "pay-year": ("Jahresliste Lohn freigeben", "Jahreslisten Lohn freigeben"),
    "pay-cert": ("Lohnausweis freigeben", "Lohnausweise freigeben"),
    "pay-rates": ("Lohn-Sätze eintragen", None),
    "pay-federal": ("Bundeswerte eintragen", None),
    "pay-tariff": ("Quellensteuer-Tarif ablegen", "Quellensteuer-Tarife ablegen"),
    "pay-void": ("Nichtige Kündigung klären", None),
    "pay-cut": ("Ferienkürzung entscheiden", None),
    "pay-final": ("Schlussabrechnung freigeben", None),
    "pay-late": ("Nachlauf freigeben", None),
    "pay-pk-out": ("Bei der Pensionskasse abmelden", None),
    "pay-fak-out": ("Bei der Familienausgleichskasse abmelden", None),
    "pay-suva-out": ("Austritt der Suva melden", None),
    "pay-uvg": ("Abredeversicherung anbieten", None),
    "pay-return": ("Sachen zurücknehmen", None),
    "pay-access": ("Zugang entziehen", None),
    "pay-death": ("Lohnnachgenuss auszahlen", None),
    "pay-reference": ("Arbeitszeugnis ausstellen", None),
    # Auftrag, Stück, Artikel
    "check": ("Prüfen", None),
    "deviation": ("Abweichung bestätigen", "Abweichungen bestätigen"),
    "deviation-bill": ("Änderung verrechnen", "Änderungen verrechnen"),
    "order-version": ("Neue Fassung prüfen", None),
    "order-due": ("Fertig bis vorbei", None),
    "order-due:wait": ("Fertig bis nicht zu halten", None),
    "pieces": ("Stücke klären", None),
    "material": ("Material des Kunden klären", None),
    "finish": ("Abschliessen", None),
    "ship": ("Bestellung versenden", "Bestellungen versenden"),
    "ship-short": ("Stück fehlt: Kunden anrufen", None),
    "proof": ("Nachweis bestätigen", "Nachweise bestätigen"),
    "piece-release": ("Stück freigeben", "Stücke freigeben"),
    "recall": ("Rückruf", "Rückrufe"),
    "conformity": ("Unterschreiben", None),
    "template-confirm": ("Fassung bestätigen", "Fassungen bestätigen"),
    "article-stock": ("Nachbestellen", None),
    "article-supply": ("Nachschub bestellen", None),
    "loop-return": ("Gerät zurückholen", None),
    "loop-stop": ("Offene Rechnung klären", None),
    "loop-missed": ("Verpassten Termin klären", None),
    # Geld
    "money-next:offer": ("Offerte stellen", "Offerten stellen"),
    "money-next:deposit": ("Anzahlungsrechnung stellen", None),
    "money-next:invoice": ("Rechnung stellen", "Rechnungen stellen"),
    "money-next:cancel": ("Stornieren", None),
    "money-send": ("Senden", None),
    "offer-ask": ("Nachfragen", None),
    "money-due": ("Mahnen", None),
    "money-collect": ("Betreibung entscheiden", None),
    "money-refund": ("Zu viel bezahlt klären", None),
    "money-register": ("Steuerpflicht im Ausland klären", None),
    "money-export-proof": ("Ausfuhrnachweis ablegen", "Ausfuhrnachweise ablegen"),
    "money-pay": ("Rechnung bezahlen", "Rechnungen bezahlen"),
    "money-bill": ("Lieferantenrechnung buchen", "Lieferantenrechnungen buchen"),
    "money-import": ("Einfuhr buchen", "Einfuhren buchen"),
    "money-rate": ("Kurs eintragen", "Kurse eintragen"),
    "bank-statement": ("Kontoauszug einlesen", "Kontoauszüge einlesen"),
    "bank-lines": ("Bankzeilen klären", None),
    "vat-return": ("MWST einreichen", "MWST-Quartale einreichen"),
    "vat-pay": ("MWST bezahlen", None),
    "books-post": ("Bücher festschreiben", None),
    "books-year": ("Jahr abschliessen", "Jahre abschliessen"),
}


#: Hier fehlt eine Angabe – sie nennt sich selbst: «Telefon ergänzen».
MISSING = {"field", "pay-admin"}


def _pair(key: str) -> Optional[tuple[str, Optional[str]]]:
    kind, *rest = key.split(":")
    return next((WORDS[k] for k in (*(f"{kind}:{r}" for r in rest), kind) if k in WORDS), None)


def _place(part: str) -> str:
    """Eine unbekannte Art heisst wie ihre Stelle («Lohn») – sie fehlt nie, sie ist nur weniger genau."""
    word = part.split(":", 1)[0].replace("-", " ")
    return word[:1].upper() + word[1:]


def word(key: str, part: str, name: Optional[str] = None) -> str:
    """Was zu tun ist: «Rechnung stellen», «Schweissen», «Prüfen | Schweissen»."""
    if name and key.split(":")[0] in MISSING:
        return f"{name} ergänzen"
    pair = _pair(key)
    if pair is not None:
        return joined([pair[0], name])
    return name or _place(part)


def many(key: str, part: str) -> str:
    """Dasselbe zu mehreren – hinter der Zahl («3 Rechnungen stellen» · «3 × Mahnen»)."""
    if key.startswith("step:"):
        return "Schritte"
    pair = _pair(key)
    return (pair[1] if pair and pair[1] else None) or f"× {pair[0] if pair else _place(part)}"
