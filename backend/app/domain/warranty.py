"""►►► **Gewährleistung und Garantie – EINE Regel** (Expertenrunde 21.12.2026, Inhaber: Variante B). ◄◄◄

Zwei verschiedene Dinge, nie verwechselt, nie das kleinere statt des grösseren:

- **Gewährleistung** – was das Gesetz und unsere AGB (Ziffer 10) verlangen. Sie beginnt mit der **Lieferung bzw.
  Abnahme** (bei einer Reparatur mit ihrem Abschluss), nie mit dem Verkauf. Kauf OR 197 ff., 210; Werkvertrag OR 367 ff.,
  371. Gegenüber Konsumenten nicht unter 2 Jahre, gebraucht nicht unter 1 Jahr (OR 210 Abs. 4, beim Werkvertrag über
  OR 371 Abs. 3); gegenüber Firmen per AGB verkürzbar (bei uns 12 Monate) – aber nur, wenn die AGB Teil des Vertrags
  sind, sonst gelten die 2 Jahre des Gesetzes. Privatkunden in DE und AT: dieselbe Mindestfrist.
- **Garantie** – unser freiwilliges Versprechen **zusätzlich** zur Gewährleistung (AGB Ziffer 11): die Dauer am Artikel
  (``articles.warranty_months``), später verlängert durch eine verkaufte Garantieverlängerung (mit Stück und Auftrag,
  E9/E10). Eine kürzere Garantie ersetzt nie die Gewährleistung – darum keine Warnung.

«Firma oder privat» ist eine Näherung (``orders.business``): wo sie falsch liegt, fällt sie zugunsten des Kunden aus.
**Nicht hier**: 5 Jahre bei einem Werk, das in ein Gebäude eingebaut ist (OR 210 Abs. 2, 371 Abs. 2 – etwa ein
Hallenkran), und 60 Tage Rügefrist dort – das prüft ein Jurist, bis dahin nicht abgebildet. Rein: keine Datenbank.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

#: Die gesetzliche Frist gegenüber Konsumenten (OR 210 Abs. 4) und ohne angenommene AGB (OR 210 Abs. 1, 371 Abs. 1).
LAW_MONTHS = 24
#: Gebraucht – gegenüber Konsumenten das Mindeste, in unseren AGB für alle (Ziffer 10).
USED_MONTHS = 12
#: Gegenüber Firmen nach unseren AGB Ziffer 10 (alle Fassungen bis 2027-01-01) – nur mit angenommenen AGB.
BUSINESS_TERMS_MONTHS = 12
#: Länder, in denen gebraucht an Private nicht unter 2 Jahre geht, ausser gesondert vereinbart (Änderungsakte U31:
#: DE und AT nach EU-Recht – die Verkürzung auf 1 Jahr nur ausdrücklich und gesondert –, LI ebenso).
USED_FULL_COUNTRIES = ("DE", "AT", "LI")


def legal_months(private: bool, used: bool, terms_accepted: bool, country: Optional[str] = None,
                 work: bool = False, used_agreed: bool = False) -> int:
    """►► **Wie lange die Gewährleistung dauert** – in Monaten ab Lieferung bzw. Abnahme. ◄◄

    - ohne angenommene AGB → 24, für alle (das Gesetz; verkürzt wird nur durch Vereinbarung);
    - gebraucht → 12 (Konsumenten nie weniger, OR 210 Abs. 4) – **ausser** an Private in DE, AT, LI: 24, wenn die
      Verkürzung nicht gesondert vereinbart ist (``used_agreed``, U31); «gebraucht» gilt nie bei Arbeit an einer Sache
      (``work`` – eine Reparatur ist neu geleistet);
    - privat → 24, nie weniger (OR 210 Abs. 4);
    - Firma → 12 (AGB Ziffer 10)."""
    if not terms_accepted:
        return LAW_MONTHS
    if used and not work:
        if private and (country or "").upper() in USED_FULL_COUNTRIES and not used_agreed:
            return LAW_MONTHS
        return USED_MONTHS
    return LAW_MONTHS if private else BUSINESS_TERMS_MONTHS


def add_months(start: date, months: int) -> date:
    """``start`` plus ganze Monate – am Monatsende der letzte Tag (31.1. + 1 → 28./29.2.)."""
    import calendar
    y, m = divmod(start.month - 1 + months, 12)
    year, month = start.year + y, m + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def legal_until(delivered: date, private: bool, used: bool, terms_accepted: bool, country: Optional[str] = None,
                work: bool = False, used_agreed: bool = False) -> date:
    """«Gewährleistung bis» – Lieferung bzw. Abnahme plus die Frist (``legal_months``)."""
    return add_months(delivered, legal_months(private, used, terms_accepted, country, work, used_agreed))


def warranty_until(delivered: date, months: Optional[int], extended: int = 0) -> Optional[date]:
    """«Garantie bis» – Lieferung bzw. Abnahme plus die Garantie des Artikels und jede Verlängerung; ohne Garantie
    keine (``None``) – dann gilt nur die Gewährleistung."""
    total = (months or 0) + extended
    return add_months(delivered, total) if total > 0 else None
