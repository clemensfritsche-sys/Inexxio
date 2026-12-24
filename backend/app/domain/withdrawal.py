"""►►► **Der Widerruf eines Vertrags, den eine Privatperson aus der EU oder dem EWR online schloss.** ◄◄◄

Das Soll (Richtlinie 2011/83/EU in der Fassung 2023/2673, gilt seit dem 19.06.2026; Inhaber 22.12.2026):

- **Art. 11a**: solange die Frist läuft, steht auf der Seite, auf der die Offerte angenommen wurde, gut lesbar
  «Vertrag widerrufen» (Abs. 1). Die Kundin nennt oder bestätigt ihren Namen, den Vertrag und wohin die Bestätigung
  geht (Abs. 2), dann «Widerruf bestätigen» (Abs. 3). Sofort geht eine Mail hinaus mit dem Inhalt der Erklärung, Datum
  und Uhrzeit (Abs. 4). Abgegeben vor Ablauf der Frist ist rechtzeitig (Abs. 5).
- **Art. 9**: 14 Tage – ab dem Vertragsschluss bei einer Leistung, ab dem **Erhalt** bei Ware. Ist auch nur eine
  Position Ware, gilt der Vertrag als Kauf (Art. 2 Ziff. 5) und die Frist beginnt mit dem Erhalt.
- **Art. 10**: ohne die Belehrung über das Widerrufsrecht – samt Hinweis auf die Funktion (Art. 6 Abs. 1 Bst. h) –
  12 Monate länger.
- **Verordnung 1182/71 Art. 3**: der Tag des Ereignisses zählt nicht mit; endet die Frist an einem Samstag, Sonntag
  oder Feiertag, endet sie mit dem nächsten Arbeitstag.

Den **Erhalt** kennt das ERP nicht, nur den Tag, an dem die Ware von uns wegging. Darum läuft die Frist bei Ware
weiter – höchstens so lange, wie das Gesetz sie überhaupt kennt (14 Tage und 12 Monate, ab dem Versand gerechnet).
Ob ein Widerruf **gilt** (ausgenommen ist die reine Lieferung nach Massen, Art. 16 Bst. c), entscheidet das Büro, nie der Code:
die Kundin wird nicht abgewiesen. Rein: keine Datenbank."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from ..core import clock

#: Die Mitgliedstaaten der EU und des EWR (IS, LI, NO) – die Schweiz gehört nicht dazu.
COUNTRIES = frozenset("AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK IS LI NO".split())
DAYS = 14
LONGER_MONTHS = 12
#: Rückzahlung spätestens so viele Tage nach dem Eingang (Art. 13 Abs. 1).
REFUND_DAYS = 14
#: Die Worte der Funktion (Art. 11a Abs. 1) – nennt die Belehrung sie, ist sie vollständig.
BUTTON = "Vertrag widerrufen"
#: Feiertage mit festem Tag, die fast überall gelten – im Zweifel einen Tag zu lang, nie zu kurz.
FIXED = frozenset({(1, 1), (1, 6), (5, 1), (8, 15), (11, 1), (12, 25), (12, 26)})
#: Bewegliche, in Tagen ab Ostersonntag: Karfreitag, Ostermontag, Auffahrt, Pfingstmontag.
MOVING = (-2, 1, 39, 50)


@dataclass(frozen=True)
class Period:
    """Bis wann die Frist läuft (``None``: sie läuft weiter, ein Ende steht nicht fest) und warum, als Satz."""
    until: Optional[date]
    why: str

    def open(self, day: date) -> bool:
        return self.until is None or day <= self.until


def easter(year: int) -> date:
    """Ostersonntag (gregorianisch, nach Butcher)."""
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    month, day = divmod(h + k - 7 * m + 114, 31)
    return date(year, month, day + 1)


def last_day(day: date) -> date:
    """Der letzte Tag der Frist: fällt er auf Samstag, Sonntag oder einen Feiertag, der nächste Arbeitstag."""
    while (day.weekday() >= 5 or (day.month, day.day) in FIXED
           or day in {easter(day.year) + timedelta(days=n) for n in MOVING}):
        day += timedelta(days=1)
    return day


def period(*, goods: bool, concluded: date, sent: Optional[date], informed: bool) -> Period:
    """►►► **Die Frist** – EINE Regel für den Knopf, das Tor und den Satz an das Büro. ◄◄◄ ``sent`` ist der Tag, an
    dem die letzte Ware von uns wegging; ``informed``: die AGB der Offerte nennen das Widerrufsrecht und den Knopf."""
    if goods and sent is None:
        return Period(None, "Sie läuft noch: die Ware ist nicht ausgeliefert.")
    start = sent if goods and sent is not None else concluded
    until = start + timedelta(days=DAYS)
    if goods:
        return Period(last_day(clock.add_months(until, LONGER_MONTHS)),
                      f"14 Tage ab dem Erhalt der Ware. Den Tag des Erhalts kennt das ERP nicht, die Ware ging am "
                      f"{start:%d.%m.%Y} hinaus.")
    if not informed:
        return Period(last_day(clock.add_months(until, LONGER_MONTHS)),
                      f"14 Tage ab der Zusage und 12 Monate länger, weil die AGB der Offerte den Knopf «{BUTTON}» "
                      f"nicht nennen.")
    return Period(last_day(until), "14 Tage ab der Zusage.")


# ─── Die Wörter der Kundin – in der Sprache der Seite ───────────────────────────────────────────────────────

LANGUAGES = ("de", "fr", "en", "it")

#: Die Erklärung (Art. 11a Abs. 2) – dieselbe auf der Seite, in der Mail und gespeichert.
STATEMENT = {
    "de": "Ich widerrufe den Vertrag zur Offerte {nr}, angenommen am {day}.",
    "fr": "Je renonce au contrat relatif à l’offre {nr}, acceptée le {day}.",
    "en": "I withdraw from the contract based on quotation {nr}, accepted on {day}.",
    "it": "Recedo dal contratto relativo all’offerta {nr}, accettata il {day}.",
}

#: Die Eingangsbestätigung (Art. 11a Abs. 4): Betreff und Text.
SUBJECT = {
    "de": "Ihr Widerruf ist eingegangen", "fr": "Nous avons bien reçu votre rétractation",
    "en": "We have received your withdrawal", "it": "Abbiamo ricevuto il Suo recesso",
}
RECEIPT = {
    "de": "Guten Tag {name}\n\nIhr Widerruf ist bei uns eingegangen, am {day} um {time} Uhr (Schweizer Zeit). "
          "Ihre Erklärung lautet:\n\n«{statement}»\n{name}\n\nBewahren Sie diese E-Mail auf. "
          "Wir melden uns bei Ihnen, wie es weitergeht.",
    "fr": "Bonjour {name}\n\nNous avons reçu votre rétractation le {day} à {time} (heure suisse). "
          "Votre déclaration:\n\n«{statement}»\n{name}\n\nConservez cet e-mail. "
          "Nous vous contacterons pour la suite.",
    "en": "Hello {name}\n\nWe received your withdrawal on {day} at {time} (Swiss time). "
          "Your statement reads:\n\n“{statement}”\n{name}\n\nPlease keep this email. "
          "We will contact you about the next steps.",
    "it": "Buongiorno {name}\n\nAbbiamo ricevuto il Suo recesso il {day} alle {time} (ora svizzera). "
          "La Sua dichiarazione:\n\n«{statement}»\n{name}\n\nConservi questa e-mail. "
          "La contatteremo per i prossimi passi.",
}


def statements(nr: str, day: str) -> dict[str, str]:
    """Die Erklärung in jeder Sprache der Seite."""
    return {lang: STATEMENT[lang].format(nr=nr, day=day) for lang in LANGUAGES}


def masked(email: str) -> str:
    """Wohin die Bestätigung geht, ohne die Adresse zu verraten – «a…@example.com»."""
    name, _, host = email.partition("@")
    return f"{name[:1]}…@{host}" if host else ""
