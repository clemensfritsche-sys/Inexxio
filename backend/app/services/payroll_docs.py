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
from ..domain.words import joined
from ..domain import payroll as pr
from . import a4, a4_flow
from .a4_flow import Block, Col, Row, Table, paragraph

MONTHS = clock.MONTHS


def chf(x: Optional[str | Decimal]) -> str:
    return "" if x is None else currency.shown(Decimal(x), "CHF")


def deducted(x: str | Decimal) -> str:
    """Ein Abzug mit seinem Zeichen – «−461.68»; was zurückkommt (Nachlauf, Nachtrag), steht ohne Minus da."""
    return chf(-Decimal(x) or Decimal(0))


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
    sender: str | list[str]
    ahv_nr: str
    function: str
    pensum: str
    since: str
    iban: str


def _lines(slip: dict) -> Table:
    """Die Zeilen in der Reihenfolge des Solls §5: Lohn, Zulagen, Brutto, Abzüge, Netto, nach
    Netto, Auszahlung."""
    def row(word: str, note: str = "", base: str = "", rate: str = "", amount: str = "", strong: bool = False) -> Row:
        return Row([(word, note), base, rate, amount], strong)
    rows = [row(ln["word"], ln["note"], amount=chf(ln["amount"])) for ln in slip["earnings"]]
    rows.append(row("Bruttolohn", amount=chf(slip["gross"]), strong=True))
    for ln in slip["deductions"]:
        if ln["kind"] == "ded_ahv" and slip.get("ahv_from"):
            until = date.fromisoformat(slip["ahv_from"]).replace(day=1)
            rows.append(row(ln["word"], f"nicht pflichtig bis 31.12.{until.year - 1}"))
            continue
        rows.append(row(ln["word"], ln["note"], chf(ln["base"]) if ln["base"] else "", f'{ln["rate"]} %' if ln["rate"] else "",
                        deducted(ln["amount"])))
    rows.append(row("Total Abzüge", amount=deducted(slip["total_deductions"]), strong=True))
    rows.append(row("Nettolohn", amount=chf(slip["net"]), strong=True))
    rows += [row(ln["word"], ln["note"], amount=chf(ln["amount"])) for ln in slip["after_net"]]
    rows.append(row("Auszahlung", amount=chf(slip["payout"]), strong=True))
    return Table([Col("Lohnart", wrap=True), Col("Basis", True), Col("Satz", True), Col("Betrag CHF", True)], rows, gap=40)


def _time(slip: dict) -> list[Block]:
    """Der Block «Zeit (Vormonat)» (Lohn 2b, Soll d2b §1.9) – Stand und Absenzen, keine Beträge."""
    from ..domain import payroll_time as pt
    lines = pt.time_lines(slip.get("time"))
    if not lines:
        return []
    return [_h("Zeit (Vormonat)"), paragraph("\n".join(lines), size=11.5, before=0, color="--fg-2")]


def _foot(slip: dict, pay: date, iban: str) -> list[Block]:
    cum = slip["cum"]
    capped = Decimal(cum["alv"]) >= Decimal(cum["alv_ceiling"]) and Decimal(cum["alv"]) > 0
    small = [f"AHV-Lohn kumuliert {chf(cum['ahv'])}",
             f"ALV-Lohn kumuliert {chf(cum['alv'])}" + (" (Höchstlohn erreicht)" if capped else ""),
             f"UVG-Lohn kumuliert {chf(cum['uvg'])}"]
    if Decimal(cum["allowance"]) > 0:
        small.append(f"Freibetrag kumuliert {chf(cum['allowance'])}")
    pay_line = (f"Zahlbar am {pay:%d.%m.%Y} auf {masked(iban)}" if Decimal(slip["payout"]) > 0
                else "Keine Zahlung in diesem Monat.")
    return [paragraph(pay_line, size=13, before=14, keep=True),
            paragraph(joined(small), size=10.5, before=8, color="--fg-3", html=a4.joined(small))]


def slip_word(slip: dict) -> str:
    """Wie das Papier heisst – Lohnabrechnung, Schlussabrechnung oder ihr Nachlauf."""
    if slip.get("late"):
        return "Nachlauf zur Schlussabrechnung"
    return "Schlussabrechnung" if slip.get("final") else "Lohnabrechnung"


def slip_html(slip: dict, head: Head, *, month: date, pay: date) -> str:
    """►►► **Die Lohnabrechnung** – Kopf, Zeilen, Auszahlung, kumulierte Löhne klein; keine
    Beiträge der Firma auf dem Papier der Person (Soll §5). ◄◄◄"""
    facts = [("Monat", month_word(month)), ("Arbeitgeberin", head.employer),
             ("AHV-Nr.", head.ahv_nr), ("Funktion", head.function), ("Pensum", head.pensum),
             ("Eintritt", head.since)]
    q = slip.get("qst")
    if q:
        facts += [("Quellensteuer", joined([q['canton'], f"Tarif {q['code']}", f"{q['rate']} %"])),
                  ("Satzbestimmend", chf(q["income"]))]
    final = slip.get("final") or slip.get("late")
    if final:
        a = date.fromisoformat(final["exit_day"])
        facts.insert(1, ("Austritt", f"{a:%d.%m.%Y}"))
    doc = a4.Doc(word=slip_word(slip), number="", numbered=True,
                 to=head.person,
                 facts=[(a, b) for a, b in facts if b], day=f"{pay:%d.%m.%Y}",
                 sender=head.sender)
    return a4_flow.render(doc, [_lines(slip), *_time(slip), *_foot(slip, pay, head.iban)])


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
    """►►► **Abrechnung über die Quellensteuern** – die Spalten von Formular 51.2.11 SG, alle auf der Breite einer Seite:
    Personennummer und Geburtsdatum stehen unter dem Namen, die Kinder unter dem Tarif. ◄◄◄"""
    cols = [Col("Name, Vorname\nPers.-Nr., geboren", wrap=True), Col("BG %\nGBG %"), Col("Gemeinde\nMutation"), Col("Zahltags-\nperiode"),
            Col("Brutto-\nlohn", True), Col("Zulagen,\nNeben-\nleistungen", True), Col("Satz-\nbestimmend", True),
            Col("Tarif\nKinder"), Col("Satz %", True), Col("Quellen-\nsteuer", True)]
    body = [Row([(r.name, joined([str(r.number), f"{r.born:%d.%m.%Y}"])), _two(r.bg), (r.town, r.mutation),
                 (f"{r.start:%d.%m.}–", f"{r.end:%d.%m.%Y}"), chf(r.gross), chf(r.allowances), chf(r.income),
                 (r.code, str(r.kids)), r.rate, chf(r.tax)]) for r in rows]
    total, provision, due = qst_totals(rows, commission_pct)
    doc = a4.Doc(word="Quellensteuer", number="", numbered=True,
                 to=[f"Kanton {canton}", "Abrechnung über die Quellensteuern"],
                 facts=[("Periode", label), ("Von–bis", f"{start:%d.%m.%Y}–{end:%d.%m.%Y}"),
                        ("Arbeitgeberin", employer),
                        ("Abrechnungsnummer", debtor or "noch keine")],
                 day=f"{clock.today():%d.%m.%Y}", currency="CHF",
                 sums=[("Total Quellensteuer", chf(total))]
                 + ([(f"abzüglich {commission_pct:.2f} % Bezugsprovision", deducted(provision))] if provision else []),
                 total=chf(due), total_label="Ablieferungspflichtig", sender=sender)
    return a4_flow.render(doc, [Table(cols, body, size=11, gap=8)])


def _two(bg: str) -> tuple[str, str]:
    """«100.0 / 80.0» – Beschäftigungsgrad oben, Gesamtgrad darunter."""
    own, _, all_ = bg.partition(" / ")
    return own, all_


def uvg_html(*, person: list[str], employer: str, sender: str | list[str], exit_day: date, until: date,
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
              + '<p style="font-size:11px;color:#666">'
              + a4.joined([employer, "Versicherer: Suva", "UVG Art. 3 Abs. 2 und 3, UVV Art. 72 Abs. 2"])
              + '</p>')
    doc = a4.Doc(word="Abredeversicherung", number="", to=person,
                 facts=[("Arbeitgeberin", employer), ("Austritt", f"{exit_day:%d.%m.%Y}"),
                        ("Versichert bis", f"{until:%d.%m.%Y}")],
                 day=f"{today:%d.%m.%Y}", letter=letter, sender=sender)
    return a4.render(doc)


# ─── Der Lohnausweis (Formular 11, Wegleitung 2026 – Soll d3 §3) ─────────────────────────────

#: Die Ziffern des Formulars 11 mit ihrem Wortlaut, in seiner Reihenfolge (Einrückung = Unterziffer).
CERTIFICATE_ROWS = (
    ("1", "Lohn soweit nicht unter Ziffer 2–7 aufzuführen"),
    ("2", "Gehaltsnebenleistungen"),
    ("2.1", "Verpflegung, Unterkunft"),
    ("2.2", "Privatanteil Geschäftsfahrzeug"),
    ("2.3", "Andere (Art angeben)"),
    ("3", "Unregelmässige Leistungen (Art angeben)"),
    ("4", "Kapitalleistungen (Art angeben)"),
    ("5", "Beteiligungsrechte gemäss Beiblatt"),
    ("6", "Verwaltungsratsentschädigungen"),
    ("7", "Andere Leistungen (Art angeben)"),
    ("8", "Bruttolohn total"),
    ("9", "Beiträge AHV/IV/EO/ALV/NBUV"),
    ("10", "Berufliche Vorsorge 2. Säule"),
    ("10.1", "Ordentliche Beiträge"),
    ("10.2", "Beiträge für den Einkauf"),
    ("11", "Nettolohn – in die Steuererklärung übertragen"),
    ("12", "Quellensteuerabzug"),
    ("13", "Spesenvergütungen – nicht im Bruttolohn (Ziffer 8) enthalten"),
    ("13.1.1", "Effektive Spesen: Reise, Verpflegung, Übernachtung"),
    ("13.1.2", "Effektive Spesen: Übrige (Art angeben)"),
    ("13.2.1", "Pauschalspesen: Repräsentation"),
    ("13.2.2", "Pauschalspesen: Auto"),
    ("13.2.3", "Pauschalspesen: Übrige (Art angeben)"),
    ("13.3", "Beiträge an die Weiterbildung"),
    ("14", "Weitere Gehaltsnebenleistungen (Art angeben)"),
)
#: Das Formular ist eine Seite: erst luftig, sonst so eng, dass alle Ziffern darauf Platz haben.
CERTIFICATE_FITS = ((12, 5), (11, 2), (10.5, 1), (10, 1))
#: Was abgezogen wird (Minus auf dem Formular).
MINUS = ("9", "10.1", "10.2")


@dataclass
class CertificateHead:
    """Was in den Feldern C, H und I steht – aus Stammdaten und Angaben."""
    person: list[str]
    ahv_nr: str
    born: Optional[date]
    employer: list[str]
    place: str
    day: date
    contact: str
    phone: str
    sender: str | list[str]


def _francs(n: Optional[int]) -> str:
    from ..domain.number import grouped
    return "" if n is None else grouped(Decimal(n))


def _certificate_rows(cert: dict) -> Table:
    rows = []
    for digit, word in CERTIFICATE_ROWS:
        art = cert["arts"].get(digit)
        shown = _francs(cert["shown"].get(digit)) if digit in cert["shown"] else ""
        if shown and digit in MINUS:
            shown = "−" + shown
        rows.append(Row([digit, f"{word} – {art}" if art else word, shown], strong=digit in ("8", "11")))
    return Table([Col("Ziffer"), Col("", wrap=True), Col("CHF ohne Rappen", True)], rows, gap=20)


def certificate_html(cert: dict, head: CertificateHead) -> str:
    """►►► **Der Lohnausweis** – ein A4-Papier im Aufbau von Formular 11 (Felder A–I, Ziffern
    1–15 in Nummer, Reihenfolge und Wortlaut des Formulars), ganze Franken, ohne Unterschrift
    (vollautomatisch, Rz 12); F angekreuzt mit Geschäftsauto (Rz 9), G leer (Entscheid 4). ◄◄◄"""
    start, end = date.fromisoformat(cert["from"]), date.fromisoformat(cert["to"])
    facts = [("C AHV-Nr.", head.ahv_nr),
             ("C Geburtsdatum", f"{head.born:%d.%m.%Y}" if head.born else ""),
             ("D Jahr", str(cert["year"])),
             ("E von – bis", f"{start:%d.%m.%Y} – {end:%d.%m.%Y}")]
    # Die Felder zum Ankreuzen über die ganze Breite – neben der Anschrift waren sie am Rand abgeschnitten.
    boxes = [["A ☒ Lohnausweis", "☐ Rentenbescheinigung"],
             [("F ☒" if cert.get("f") else "F ☐") + " Unentgeltliche Beförderung zwischen Wohn- und Arbeitsort",
              "G ☐ Kantinenverpflegung / Lunch-Checks"]]
    ticks = paragraph("\n".join(map(joined, boxes)), size=11.5, before=0, after=10, html="<br>".join(map(a4.joined, boxes)))
    remarks = "\n".join(cert["remarks"]) or "–"
    note = "Vollautomatisch erstellt – ohne Unterschrift (Wegleitung Rz 12)."
    place = ["I", f"{head.place}, {head.day:%d.%m.%Y}", *head.employer]
    asks = [f"Auskunft: {head.contact}", head.phone or ""]
    sign = paragraph("\n".join([joined(place), joined(asks), note]),
                     html=f'{a4.joined(place)}<br>{a4.joined(asks)}<br><span style="color:var(--fg-3)">{escape(note)}</span>')
    flow = [ticks, _certificate_rows(cert), _h("15. Bemerkungen"), paragraph(remarks, size=11.5, before=0), sign]
    doc = a4.Doc(word="Lohnausweis", number="", numbered=True, to=head.person,
                 facts=[(a, b) for a, b in facts if b], day=f"{head.day:%d.%m.%Y}",
                 sender=head.sender)
    return a4_flow.render(doc, flow, fits=CERTIFICATE_FITS)


# ─── Die Jahreslisten (Soll d3 §4) ───────────────────────────────────────────────────────────

def _table(cols: list[tuple[str, str, bool]], rows: list[dict], total: bool = False) -> Table:
    """Eine Tabelle: Spalten (Schlüssel, Kopf, rechtsbündig mit Betrag); die erste Textspalte bricht um, ``total``: letzte Zeile fett."""
    wrap = next((i for i, (k, _, money) in enumerate(cols) if not money and k in ("name", "word", "period")), 0)

    def cell(r: dict, k: str, money: bool) -> str | tuple[str, str]:
        if money:
            return chf(r[k]) if r.get(k) is not None else ""
        under = str(r.get(f"{k}_under") or "")
        return (str(r.get(k) or ""), under) if under else str(r.get(k) or "")
    return Table([Col(w, money, wrap=i == wrap) for i, (_, w, money) in enumerate(cols)],
                 [Row([cell(r, k, money) for k, _, money in cols], strong=total and i == len(rows) - 1)
                  for i, r in enumerate(rows)], size=11, gap=10)


def _h(text: str) -> Block:
    return paragraph(text, size=12, weight=600, before=16, after=5, keep=True)


def _span(r: dict) -> str:
    a, b = date.fromisoformat(r["from"]), date.fromisoformat(r["to"])
    return f"{a:%d.%m.}–{b:%d.%m.}"


def ahv_flow(data: dict) -> list[Table | Block]:
    rows = [{**r, "span": _span(r), "span_under": r["canton"], "name_under": _born(r)} for r in data["rows"]]
    cols = [("ahv_nr", "AHV-Nr.", False), ("name", "Name, Vorname\ngeboren", False),
            ("span", "Dauer\nKanton", False),
            ("ahv_due", "AHV-\npflichtig", True), ("allowance", "Freibetrag", True),
            ("ahv_base", "AHV-Lohn", True), ("alv_base", "ALV-Lohn", True), ("fak_base", "FAK-Lohn", True)]
    total = {**data["totals"], "name": "Summe"}
    akonto = [{"period": a["period"], "amount": a["amount"],
               "note": "gemeldet ohne Betrag – zählt 0" if a["amount"] is None else ""}
              for a in data["akonto"]]
    out = [_table(cols, rows + [total], True), _h("Beiträge – Summe der Monatsabrechnungen"),
           _table(_CONTRIB, data["contributions"] + [{"word": "Total", "amount": data["total"], "kasse": data["kasse"]}], True),
           _note(data["rounding"])]
    if data["allowances"]:
        out += [_h("Ausbezahlte Familienzulagen"),
                _table([("name", "Person", False), ("child", "Kind", False), ("word", "Art", False),
                        ("months", "Monate", False), ("amount", "Betrag", True)], data["allowances"])]
    return [*out, _h("Abgleich mit dem Akonto"),
            _table([("period", "Periode", False), ("note", "", False), ("amount", "Akonto", True)],
                   akonto + [{"period": "Total", "amount": data["akonto_total"]},
                             {"period": "Ausgleich (Beiträge − Akonto)", "amount": data["balance"]}], True)]


#: Die Spalten der Beiträge bzw. Prämien: gemeldet (Σ Abrechnungen), Hinweis der Kasse, Unterschied.
_CONTRIB = [("word", "Beitrag", False), ("amount", "Σ Abrechnungen", True),
            ("kasse", "Hinweis: auf der Jahressumme", True), ("difference", "Unterschied", True)]


def _note(text: str) -> Block:
    return paragraph(text, size=10, before=5, color="--fg-3")


def _born(r: dict) -> str:
    return f"{date.fromisoformat(r['born']):%d.%m.%Y}" if r.get("born") else ""


def suva_flow(data: dict) -> list[Table | Block]:
    cols = [("name", "Name, Vorname", False), ("span", "Dauer", False),
            ("uvg_due", "UVG-pflichtig", True), ("over", "über Höchstbetrag", True),
            ("bu", "BU-Lohn", True), ("nbu", "NBU-Lohn", True)]
    rows = [{**r, "span": _span(r)} for r in data["rows"]]
    total = {"name": "Summe", "uvg_due": data["uvg_due"], "over": data["over"], "bu": data["bu"],
             "nbu": data["nbu"]}
    groups = [{"word": {"female": "Frauen", "male": "Männer"}[k], **g}
              for k, g in data["groups"].items()]
    out: list[Table | Block] = [_table(cols, rows + [total], True)]
    if groups:
        out += [_h("Nach Frauen und Männern"), _table(
            [("word", "", False), ("uvg_due", "UVG-pflichtig", True), ("bu", "BU-Lohn", True),
             ("nbu", "NBU-Lohn", True)], groups)]
    e = data["expected"]
    return [*out, _h("Prämien – Summe der Monatsabrechnungen"),
            _table([("word", "Prämie", False)] + _CONTRIB[1:], data["control"]), _note(data["rounding"]),
            _h("Erwartete Lohnsumme des Folgejahres"),
            _table([("word", "", False), ("amount", "CHF", True)],
                   [{"word": "eingetragen vom Arbeitgeber" if e["changed"] else "aus den Verträgen am 1.1.", "amount": e["value"]}])]


def pk_flow(data: dict) -> list[Table | Block]:
    rows = [{**r, "name_under": _born(r),
             "left": f"{date.fromisoformat(r['left_on']):%d.%m.%Y}" if r.get("left_on") else "",
             "pensum": f"{r['pensum']} %" if r.get("pensum") else ""} for r in data["rows"]]
    before = data["year"] - 1
    return [_table([("ahv_nr", "AHV-Nr.", False), ("name", "Name, Vorname\ngeboren", False), ("pensum", "Pensum", False),
                    ("yearly", f"Jahreslohn\n1.1.{data['year']}", True), ("left", "Austritt", False),
                    ("employee", f"Beiträge\nPerson {before}", True), ("employer", f"Beiträge\nFirma {before}", True)],
                   rows + [{"name": "Summe", "employee": data["employee"], "employer": data["employer"]}], True)]


#: Je Liste: Wort, Papier.
LIST_PAPERS = {"ahv": ("AHV-Lohnbescheinigung", ahv_flow), "suva": ("Suva-Lohnsummen", suva_flow),
               "pk": ("PK-Lohnmeldung", pk_flow)}


def list_html(kind: str, data: dict, *, year: int, employer: str, numbers: list[tuple[str, str]],
              day: date, sender: str) -> str:
    """►►► **Eine Jahresliste** als A4-Papier (Soll d3 §4) – aus den Abrechnungen abgeleitet. ◄◄◄"""
    word, body = LIST_PAPERS[kind]
    doc = a4.Doc(word=word, number="", numbered=True, to=[employer, f"{word} {year}"],
                 facts=[("Jahr", str(year))] + [(a, b) for a, b in numbers if b],
                 day=f"{day:%d.%m.%Y}", sender=sender)
    return a4_flow.render(doc, body(data))
