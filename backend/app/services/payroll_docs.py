"""►►► **Die Papiere des Lohns** – Lohnabrechnung (Soll 2a §5, OR 323b) und Abrechnung der
Quellensteuer (Formular 51.2.11 SG), beide aus der einen A4-Vorlage (``services/a4``). ◄◄◄

Rein aus dem, was die Abrechnung eingefroren hat (``wage_slips.slip``) und den Stammdaten –
gerechnet wird hier nichts ausser Summen der Abrechnung der Quellensteuer. Die Nummer der
Lohnabrechnung ist die des Dokuments (``a4.NR_MARK``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from html import escape
from typing import Optional

from ..core import clock
from ..domain import currency
from ..domain import iban as ib
from ..domain import payroll as pr
from . import a4

MONTHS = clock.MONTHS


def chf(x: Optional[str | Decimal]) -> str:
    return "" if x is None else currency.shown(Decimal(x), "CHF")


def month_word(month: date) -> str:
    """«Januar 2027»."""
    return f"{MONTHS[month.month - 1]} {month.year}"


def masked(iban: str) -> str:
    """Die IBAN gekürzt (Plan §9.1): Land und Prüfziffer, dann nur die letzten fünf Zeichen."""
    text = ib.compact(iban)
    shown = text[:4] + "•" * (len(text) - 9) + text[-5:]
    return ib.grouped(shown)


@dataclass
class Head:
    """Was im Kopf der Lohnabrechnung steht – aus Stammdaten, Anstellung und Angaben."""
    person: list[str]
    employer: str
    sender: str
    ahv_nr: str
    function: str
    pensum: str
    since: str
    iban: str


def _row(word: str, note: str = "", base: str = "", rate: str = "", amount: str = "",
         strong: bool = False) -> str:
    style = ' style="font-weight:600"' if strong else ""
    return (f'<tr{style}><td class="t">{escape(word)}'
            + (f'<div class="sub">{escape(note)}</div>' if note else "")
            + f'</td><td class="r num">{escape(base)}</td><td class="r num">{escape(rate)}</td>'
            f'<td class="r num">{escape(amount)}</td></tr>')


def _lines(slip: dict) -> str:
    """Die Zeilen in der Reihenfolge des Solls §5: Lohn, Zulagen, Brutto, Abzüge, Netto, nach
    Netto, Auszahlung."""
    rows = []
    for ln in slip["earnings"]:
        rows.append(_row(ln["word"], ln["note"], amount=chf(ln["amount"])))
    rows.append(_row("Bruttolohn", amount=chf(slip["gross"]), strong=True))
    for ln in slip["deductions"]:
        if ln["kind"] == "ded_ahv" and slip.get("ahv_from"):
            until = date.fromisoformat(slip["ahv_from"]).replace(day=1)
            rows.append(_row(ln["word"], f"nicht pflichtig bis 31.12.{until.year - 1}"))
            continue
        rate = f'{ln["rate"]} %' if ln["rate"] else ""
        rows.append(_row(ln["word"], ln["note"], chf(ln["base"]) if ln["base"] else "", rate,
                         "−" + chf(ln["amount"])))
    rows.append(_row("Total Abzüge", amount="−" + chf(slip["total_deductions"]), strong=True))
    rows.append(_row("Nettolohn", amount=chf(slip["net"]), strong=True))
    for ln in slip["after_net"]:
        rows.append(_row(ln["word"], ln["note"], amount=chf(ln["amount"])))
    rows.append(_row("Auszahlung", amount=chf(slip["payout"]), strong=True))
    head = ('<th class="lbl">Lohnart</th><th class="lbl r">Basis</th><th class="lbl r">Satz</th>'
            '<th class="lbl r">Betrag CHF</th>')
    return (f'<table class="pos" style="margin-top:0"><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>')


def _time(slip: dict) -> str:
    """Der Block «Zeit (Vormonat)» (Lohn 2b, Soll d2b §1.9) – Stand und Absenzen, keine Beträge."""
    from ..domain import payroll_time as pt
    lines = pt.time_lines(slip.get("time"))
    if not lines:
        return ""
    body = "".join(f'<div>{escape(x)}</div>' for x in lines)
    return (f'<p style="margin:14px 0 4px;font-size:12px;font-weight:600">Zeit (Vormonat)</p>'
            f'<div style="font-size:11.5px;color:var(--fg-2)">{body}</div>')


def _foot(slip: dict, pay: date, iban: str) -> str:
    cum = slip["cum"]
    capped = Decimal(cum["alv"]) >= Decimal(cum["alv_ceiling"]) and Decimal(cum["alv"]) > 0
    small = [f"AHV-Lohn kumuliert {chf(cum['ahv'])}",
             f"ALV-Lohn kumuliert {chf(cum['alv'])}" + (" (Höchstlohn erreicht)" if capped else ""),
             f"UVG-Lohn kumuliert {chf(cum['uvg'])}"]
    if Decimal(cum["allowance"]) > 0:
        small.append(f"Freibetrag kumuliert {chf(cum['allowance'])}")
    pay_line = (f"Zahlbar am {pay:%d.%m.%Y} auf {masked(iban)}" if Decimal(slip["payout"]) > 0
                else "Keine Zahlung in diesem Monat.")
    return (f'<p style="margin:14px 0 0;font-size:13px">{escape(pay_line)}</p>'
            f'<p style="margin:10px 0 0;font-size:10.5px;color:var(--fg-3)">'
            f'{escape(" · ".join(small))}</p>')


def slip_html(slip: dict, head: Head, *, month: date, pay: date) -> str:
    """►►► **Die Lohnabrechnung** – Kopf, Zeilen, Auszahlung, kumulierte Löhne klein; keine
    Beiträge der Firma auf dem Papier der Person (Soll §5). ◄◄◄"""
    facts = [("Monat", month_word(month)), ("Arbeitgeberin", head.employer),
             ("AHV-Nr.", head.ahv_nr), ("Funktion", head.function), ("Pensum", head.pensum),
             ("Eintritt", head.since)]
    q = slip.get("qst")
    if q:
        facts += [("Quellensteuer", f"{q['canton']} · Tarif {q['code']} · {q['rate']} %"),
                  ("Satzbestimmend", chf(q["income"]))]
    final = slip.get("final")
    if final:
        a = date.fromisoformat(final["exit_day"])
        facts.insert(1, ("Austritt", f"{a.day}.{a.month}.{a.year}"))
    doc = a4.Doc(word="Schlussabrechnung" if final else "Lohnabrechnung", number="", numbered=True,
                 to=head.person,
                 facts=[(a, escape(b)) for a, b in facts if b], day=f"{pay:%d.%m.%Y}",
                 letter=_lines(slip) + _time(slip) + _foot(slip, pay, head.iban), sender=head.sender)
    return a4.render(doc)


# ─── Die Abrechnung der Quellensteuer (Formular 51.2.11) ─────────────────────────────────────

@dataclass
class QstRow:
    """Eine Zeile des Formulars – je Person und Zahltagsperiode."""
    number: int
    born: date
    name: str
    bg: str
    town: str
    mutation: str
    start: date
    end: date
    gross: Decimal
    allowances: Decimal
    income: Decimal
    code: str
    kids: int
    rate: str
    tax: Decimal


#: Unter diesem Betrag gibt es keine Bezugsprovision (Schnittstellen §2.4).
PROVISION_MIN = Decimal(10)


def qst_totals(rows: list[QstRow], commission_pct: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Total, Bezugsprovision (``round5``) und ablieferungspflichtiger Betrag. Eine Provision
    unter CHF 10 gibt es nicht (Schnittstellen §2.4) – dann 0."""
    total = sum((r.tax for r in rows), Decimal(0))
    provision = pr.round5(total * commission_pct / 100)
    if provision < PROVISION_MIN:
        provision = Decimal(0)
    return total, provision, total - provision


def qst_html(*, canton: str, label: str, start: date, end: date, employer: str, sender: str,
             debtor: Optional[str], rows: list[QstRow], commission_pct: Decimal) -> str:
    """►►► **Abrechnung über die Quellensteuern** – die Spalten von Formular 51.2.11 SG. ◄◄◄"""
    cols = ("Pers.-Nr.", "Geburtsdatum", "Name, Vorname", "BG/GBG %", "Gemeinde", "Mutation",
            "Zahltagsperiode", "Bruttolohn", "Zulagen, Nebenleistungen", "Satzbestimmend", "Tarif",
            "Kinder", "Satz %", "Quellensteuer")
    th = "".join(f'<th class="lbl{" r" if i >= 7 else ""}">{escape(c)}</th>'
                 for i, c in enumerate(cols))
    body = "".join(
        f"<tr><td class='num'>{r.number}</td><td class='num'>{r.born:%d.%m.%Y}</td>"
        f"<td>{escape(r.name)}</td><td class='num'>{escape(r.bg)}</td><td>{escape(r.town)}</td>"
        f"<td>{escape(r.mutation)}</td><td class='num'>{r.start:%d.%m.}–{r.end:%d.%m.%Y}</td>"
        f"<td class='r num'>{chf(r.gross)}</td><td class='r num'>{chf(r.allowances)}</td>"
        f"<td class='r num'>{chf(r.income)}</td><td>{escape(r.code)}</td>"
        f"<td class='num'>{r.kids}</td><td class='r num'>{escape(r.rate)}</td>"
        f"<td class='r num'>{chf(r.tax)}</td></tr>" for r in rows)
    total, provision, due = qst_totals(rows, commission_pct)
    table = (f'<table class="pos" style="margin-top:0;font-size:10px"><thead><tr>{th}</tr></thead>'
             f"<tbody>{body}</tbody></table>")
    doc = a4.Doc(word="Quellensteuer", number="", numbered=True,
                 to=[f"Kanton {canton}", "Abrechnung über die Quellensteuern"],
                 facts=[("Periode", escape(label)), ("Von–bis", f"{start:%d.%m.%Y}–{end:%d.%m.%Y}"),
                        ("Arbeitgeberin", escape(employer)),
                        ("Abrechnungsnummer", escape(debtor or "noch keine"))],
                 day=f"{clock.today():%d.%m.%Y}", letter=table, currency="CHF",
                 sums=[("Total Quellensteuer", chf(total)),
                       (f"abzüglich {commission_pct:.2f} % Bezugsprovision", "−" + chf(provision))],
                 total=chf(due), total_label="Ablieferungspflichtig", sender=sender)
    return a4.render(doc)


def uvg_html(*, person: list[str], employer: str, sender: str, exit_day: date, until: date,
             today: date) -> str:
    """►►► **Das Papier «Abredeversicherung»** (UVG Art. 3, UVV Art. 72 Abs. 2) – fester Text, ohne
    Betrag (die Prämie gehört der Suva), keine Unterschrift (d3_recht §6.3). ◄◄◄"""
    a, n = clock.written(exit_day), clock.written(until)
    paras = [
        f"Ihr Arbeitsverhältnis endet am {a}. Gegen Unfälle in der Freizeit (Nichtberufsunfälle) "
        f"sind Sie noch bis und mit {n} bei der Suva versichert.",
        "Mit einer Abredeversicherung der Suva verlängern Sie diesen Schutz um einen bis höchstens "
        f"sechs Monate. Sie muss <strong>bis {n} abgeschlossen und bezahlt</strong> sein; danach ist "
        "es nicht mehr möglich.",
        "Abschliessen: online bei der Suva (suva.ch/abredeversicherung). Die Prämie legt die Suva fest.",
        "Sie brauchen keine Abredeversicherung, wenn Sie gleich danach mindestens 8 Stunden je Woche "
        "bei einer neuen Arbeitgeberin arbeiten oder Arbeitslosenentschädigung beziehen – dann sind "
        "Sie dort versichert.",
        "Ohne Erwerb sind Unfälle sonst über Ihre Krankenkasse versichert (mit Franchise und "
        "Selbstbehalt); melden Sie dort die Unfalldeckung wieder an.",
        "Eine Krankentaggeld-Versicherung hat die Firma nicht; es gibt darum kein Übertrittsrecht.",
    ]
    letter = ('<h2 style="font-size:15px;margin:0 0 12px">Ihre Unfallversicherung nach dem Austritt</h2>'
              + "".join(f"<p>{p if '<strong>' in p else escape(p)}</p>" for p in paras)
              + f'<p style="font-size:11px;color:#666">{escape(employer)} · Versicherer: Suva · '
                'UVG Art. 3 Abs. 2 und 3, UVV Art. 72 Abs. 2</p>')
    doc = a4.Doc(word="Abredeversicherung", number="", to=person,
                 facts=[("Arbeitgeberin", escape(employer)), ("Austritt", f"{exit_day:%d.%m.%Y}"),
                        ("Versichert bis", f"{until:%d.%m.%Y}")],
                 day=f"{today:%d.%m.%Y}", letter=letter, sender=sender)
    return a4.render(doc)
