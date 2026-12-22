"""►►► **Der Kontenplan zum Gegenlesen** (Buchhaltung 3b) – rein. ◄◄◄

* ``example`` – eine erfundene Firma mit den Vorgängen eines Quartals und einem Jahresabschluss, gebucht mit derselben Übersetzung
  wie die echten Bücher: wer gegenliest, sieht nicht nur Namen, sondern Buchungen (Soll ``docs/konzept/buchhaltung-start.md`` Etappe 3a).
* ``checksum`` – über Konten, Übersetzung und diese Buchungen. **Ändert sich eines davon, gilt die Unterschrift nicht mehr** und
  der Plan wird neu gegengelesen, bevor weiter festgeschrieben wird.
* ``QUESTIONS`` – was die Person von aussen entscheiden soll.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from functools import lru_cache
from itertools import count
from typing import Iterator, Optional

from . import accounts as ac
from . import ledger as lg
from . import money as m
from . import vat_place as vp
from . import vat_return as vr
from . import year as dy

D = Decimal
_JAN, _MAR = date(2027, 1, 1), date(2027, 3, 1)

#: ►► **Offene Fragen an die Person von aussen** – zuoberst auf dem Papier. ◄◄
QUESTIONS: tuple[str, ...] = (
    "Goodwill: linear über fünf Jahre auf 801 – einverstanden?",
    "Anlagen direkt abgeschrieben auf 161, höchstens der halbe Satz des Merkblatts der ESTV – einverstanden?",
    "Eine Teilrechnung wird erst mit der Schlussrechnung Ertrag; was im alten Jahr abgenommen ist, grenzt der Jahresabschluss ab "
    "(141 und 202 an 401) – einverstanden?",
    "Offene EUR-Posten und das EUR-Konto stehen zum Kurs des 31. Dezembers, Gewinn und Verlust auf 822 – einverstanden?",
    "Angefangene Arbeiten und selbst gemachte Teile: Material, Fremdarbeit und Stunden, ohne Gewinn, höchstens der Verkaufspreis – "
    "einverstanden? Auf das Warendrittel verzichten wir.",
    "Ferien und Überstunden: 100 % des Stundenlohns und die Beiträge der Firma, je Person nie unter 0 – einverstanden?",
    "Steuern: Rückstellung aus dem Gewinn mit den Sätzen des Kantons, Stand 2026 – stimmt der Satz am Sitz?",
    "Zins auf Darlehen von Beteiligten geht auf 821 – ist die Verrechnungssteuer zu melden?",
    "Der Zins eines Darlehens steht oft in derselben Rate wie die Rückzahlung – teilen wir ihn im Abschluss mit einer Umbuchung?",
    "Verkauf einer Anlage: der Erlös geht zuerst auf 401 und wird auf 841 umgebucht – einverstanden?",
    "Fehlt ein Konto, das Sie für den Abschluss brauchen?",
)

#: Eine Buchung des Beispiels: was geschah, welche Konten.
Story = list[tuple[str, lg.Moves]]


class _Example:
    def __init__(self) -> None:
        self.ids = count(1)
        self.story: Story = []

    def fact(self, kind: str, code: str, net: str, tax: str = "0", *, prepaid: bool = False, **more) -> lg.Fact:
        rate = D("8.10") if tax != "0" or code == m.ACQUISITION else D(0)
        return lg.Fact(vr.Event(next(self.ids), kind, _JAN, (vr.Row(code, rate, D(net), D(tax)),), prepaid), **more)

    def paid(self, amount: str, method: str = "bank") -> lg.Fact:
        return self.fact(m.PAYMENT, "none", amount, method=method)

    def voucher(self, v: lg.Voucher, *steps: tuple[str, lg.Fact]) -> None:
        for text, f in steps:
            self.story.append((text, [(p.account, p.chf) for p in v.post(f)]))

    def bank(self, text: str, amount: str) -> None:
        self.story.append((f"Bankauszug: {text}", lg.bank_line(D(amount), ac.BANK)))

    def free(self, text: str, moves: lg.Moves) -> None:
        self.story.append((text, [(p.account, p.chf) for p in lg.merged("x", _JAN, moves)]))


def _sales(x: _Example) -> None:
    x.voucher(lg.Voucher(True), ("Rechnung A", x.fact(m.INVOICE, "normal", "10000", "810")), ("Rechnung A bezahlt", x.paid("10810")))
    x.bank("Rechnung A", "10810")
    last = x.fact(m.INVOICE, "normal", "6000", "486")
    x.voucher(lg.Voucher(True), ("Anzahlungsrechnung B", x.fact(m.DEPOSIT, "normal", "3000", "243")),
              ("Anzahlung B bezahlt", x.paid("3243")), ("Schlussrechnung B über 9'000, Rest 6'000", last),
              ("Gutschrift auf B", x.fact(m.CREDIT, "normal", "200", "16.20", credits=last.event.id)))
    x.bank("Anzahlung B", "3243")
    x.voucher(lg.Voucher(True), ("Rechnung C, Export", x.fact(m.INVOICE, vp.EXPORT, "5000")), ("Rechnung C bezahlt", x.paid("5000")))
    x.bank("Rechnung C", "5000")
    x.voucher(lg.Voucher(True), ("Vorauszahlung D mit Quittung, noch ohne Rechnung",
                                 x.fact(m.PAYMENT, "normal", "462.53", "37.47", prepaid=True, method="bank")))
    x.bank("Vorauszahlung D", "500")
    x.voucher(lg.Voucher(True), ("Rechnung E", x.fact(m.INVOICE, "normal", "500", "40.50")),
              ("Rechnung E online mit Karte bezahlt", x.fact(m.PAYMENT, "normal", "500", "40.50", method=m.ONLINE)))
    x.bank("Auszahlung des Kartendienstes", "524.53")
    x.free("Die Auszahlung enthält Rechnung E, die Gebühr ist der Unterschied", lg.payout(D("524.53"), D("540.50")))


def _purchases(x: _Example) -> None:
    x.voucher(lg.Voucher(False), ("Material für einen Auftrag",
                                  x.fact(m.SUPPLIER_INVOICE, "normal", "3000", "243", split=(("normal", m.GOODS, D(3000)),))),
              ("2 % Skonto", x.fact(m.WRITEOFF, "normal", "60", "4.86", reason="Skonto")), ("Material bezahlt", x.paid("3178.14")))
    x.bank("Material", "-3178.14")
    x.voucher(lg.Voucher(False, "it"), ("Telefon", x.fact(m.SUPPLIER_INVOICE, "normal", "100", "8.10")),
              ("Telefon bezahlt", x.paid("108.10")))
    x.bank("Telefon", "-108.10")
    x.voucher(lg.Voucher(False, "asset"), ("Neue Maschine, noch offen", x.fact(m.SUPPLIER_INVOICE, "normal", "12000", "972")))
    x.voucher(lg.Voucher(False, "it"), ("Software aus dem Ausland, mit Bezugsteuer", x.fact(m.SUPPLIER_INVOICE, m.ACQUISITION, "200")),
              ("Software bezahlt", x.paid("200")))
    x.bank("Software", "-200")
    x.voucher(lg.Voucher(False), ("Einfuhrsteuer", x.fact(m.IMPORT, m.IMPORT, "0", "48.60")), ("Einfuhrsteuer bezahlt", x.paid("48.60")))
    x.bank("Einfuhrsteuer", "-48.60")


#: Eine Lohnabrechnung, wie der Lohnlauf sie liefert: brutto 5'000, Abzüge 600, Beiträge der Firma 650.
SLIP = {"earnings": [{"kind": "wage", "amount": "5000.00"}], "deductions": [{"kind": "ded_ahv", "amount": "600.00"}],
        "after_net": [], "employer": {"total": "650.00"}, "payout": "4400.00"}


def example() -> Story:
    """►►► **Das erste Quartal der Beispielfirma** – Vorgang für Vorgang. ◄◄◄"""
    x = _Example()
    x.bank("Stammkapital", "20000")
    x.free("Stammkapital einbezahlt", lg.bank_word("capital", D(20000)))
    x.free("Kauf des Betriebs", lg.takeover({"assets": D(65000), "goods": D(15000), "claims": D(0), "goodwill": D(10000),
                                             "debts": D(0)}, D(90000)))
    x.bank("erster Teil des Kaufpreises", "-10000")
    x.free("Erster Teil des Kaufpreises", lg.bank_word("takeover", D(-10000)))
    x.voucher(lg.Voucher(False, "advice"), ("Notar 2026, ohne Vorsteuer", x.fact(m.SUPPLIER_INVOICE, "none", "1081")),
              ("Notar privat bezahlt", x.paid("1081", m.PRIVATE)))
    x.free("Vorsteuer des Notars nachträglich (Ziffer 410)", lg.hand_entry("410", D(81), "advice"))
    _sales(x)
    _purchases(x)
    x.free("Lohnabrechnung", lg.wages(SLIP, _MAR))
    x.free("Zahlungsdatei der Löhne", lg.wage_file(D(4400)))
    x.bank("Lohn", "-4400")
    x.free("Abschreibung der Anlagen", lg.depreciation(D(2900), D(0)))
    lost = sum((lg.goodwill(D(10000), n) for n in (1, 2, 3)), D(0))
    x.free("Abschreibung Goodwill, drei Monate", lg.goodwill_moves(lost))
    x.bank("Kontogebühr", "-15")
    x.free("Kontogebühr", lg.bank_word("fee", D(-15)))
    _year_end(x)
    return x.story


def _year_end(x: _Example) -> None:
    """Jeder Punkt des Jahresabschlusses einmal – die Abgrenzungen gehen am 1. Januar mit derselben Buchung zurück."""
    before = dy.Before(totals(x.story), foreign={ac.CUSTOMERS: (D(1000), D(940))})
    for text, item, amount, more in (
            ("Lager 18'000", dy.STOCK, "18000", {}), ("Angefangene Aufträge 4'000", dy.WIP, "4000", {}),
            ("Kosten Dezember, Rechnung im Januar", dy.LATE, "300", {"debit": 704}),
            ("Versicherung bezahlt, gilt fürs neue Jahr", dy.PREPAID, "120", {"credit": 703}),
            ("Arbeit im Dezember geliefert, davon 462.53 als Anzahlung", dy.UNBILLED, "2000", {"extra": D("462.53")}),
            ("Miete für Januar schon verrechnet", dy.AHEAD, "150", {}),
            ("Offene Ferien und Stunden 900", dy.HOLIDAY, "900", {}), ("Sozialversicherungen laut Schlussabrechnung 1'300", dy.SOCIAL, "1300", {}),
            ("Garantiefälle 500", dy.WARRANTY, "500", {}), ("Unsichere Kunden 400", dy.DOUBTFUL, "400", {}),
            ("Offene EUR 1'000, im Buch 940, Kurs am Jahresende 0.92", dy.RATE, "0", {"extra": D("0.92")}),
            ("Steuern geschätzt 700", dy.TAX, "700", {})):
        x.free(f"Jahresabschluss: {text}", dy.moves_of(dy.Entry(0, item, D(amount), **more), before))


def totals(story: Story) -> dict[int, Decimal]:
    """Je Konto der Saldo des Beispiels."""
    return lg.balances((p for _, moves in story for p in lg.merged("x", _JAN, moves)), _JAN)


def _tables() -> Iterator[tuple[str, dict]]:
    yield "groups", {k: asdict(g) for k, g in ac.GROUPS.items()}
    yield "accounts", {str(n): asdict(a) for n, a in ac.ACCOUNTS.items()}
    for name in ("INCOME", "PAID_IN", "PAID_OUT", "COSTS", "BILL_LINES", "WORDS", "WAGES", "TAKEOVER"):
        yield name, {str(k): v for k, v in getattr(ac, name).items()}
    yield "YEAR", {k: [i.account, i.sign, i.against, dy.goes_back(dy.Entry(0, k, D(1)))] for k, i in dy.ITEMS.items()}


#: ►► Wer eine Regel in ``domain/ledger`` ändert, die weder in den Tabellen noch in der Beispielfirma steht, zählt hier eins hoch: der
#: Plan wird neu gegengelesen, und was nach dem alten festgeschrieben ist, bleibt ohne Vergleich stehen. ◄◄
RULES = 2


@lru_cache(maxsize=1)
def checksum() -> str:
    """►► **Woran man merkt, dass sich der Plan geändert hat.** ◄◄"""
    story = [[text, [[a, f"{chf:.2f}"] for a, chf in moves]] for text, moves in example()]
    raw = json.dumps([dict(_tables()), story, lg.GOODWILL_MONTHS, RULES], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def used_for(account: int) -> Optional[str]:
    """Was von selbst auf dieses Konto geht – für das Papier (die Wörter der Kostenarten und der Bank)."""
    from . import bank_words, cost_kinds
    found = [cost_kinds.KINDS[k].word for k, a in ac.COSTS.items() if a == account]
    found += [bank_words.word_of(k) for k, a in ac.WORDS.items() if a == account]
    return ", ".join(dict.fromkeys(found)) or None
