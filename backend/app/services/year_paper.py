"""►► **Die Jahresrechnung und das Inventar auf Papier** (Buchhaltung 4) – Bilanz, Erfolgsrechnung, Anhang (OR 958 bis 959c). ◄◄
Gezeichnet mit der einen A4-Vorlage; was gerechnet wird, steht in ``year_close`` und ``domain/year``."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from ..core import clock
from ..domain import accounts as ac
from ..domain import currency as cur
from ..domain import year as dy
from ..domain.errors import Conflict
from ..models import Document, UserProfile
from . import a4, assets, documents, legal, objects, sites
from .inventory import Item
from .year_close import Year

ZERO = Decimal(0)
Block = tuple[str, str]


def file(y: Year, actor: UserProfile, art: str, html: str, n: int, field: str, part: str) -> Document:
    """Ablegen, nur für den Admin sichtbar, im Feld der Gesellschaft."""
    name = f"{y.year} {sites.legal_name(y.company)}" + (f" ({n})" if n > 1 else "")
    doc, _ = documents.file(y.db, raw=html.encode("utf-8"), filename=f"{art.lower()}-{y.year}-{y.nr}-{n}.html", mime="text/html", art=art,
                            name=name, source="books", refs=[], actor=actor, viewers=[actor.object_id], facts={"year": y.year})
    documents.set_field(y.db, document_object_id=doc.object_id, object_id=y.nr, part=part, field=field)
    return doc


def _money(chf: Decimal) -> str:
    return f"{chf:,.2f}".replace(",", "'")


def _row(word: str, *amounts: Optional[Decimal], kind: str = "row") -> Block:
    return kind, "\t".join([word, *("" if a is None else _money(a) for a in amounts)])


def previous(y: Year) -> Optional[Year]:
    """Das Vorjahr – für die Vergleichszahlen (OR 958d Abs. 2)."""
    return Year(y.db, y.company, y.year - 1) if y.year - 1 in y.years else None


def balance_of(y: Year) -> dy.Statement:
    found = dy.balance_sheet(y.saldo, y.profit, y.short(), y.turned())
    left, right = (sum((sum(found[p].values(), ZERO) for p in parts), ZERO)
                   for parts in ((dy.CURRENT, dy.FIXED), (dy.SHORT, dy.LONG, dy.OWN)))
    if left != right:
        raise Conflict(f"Die Bilanz geht nicht auf: Aktiven {cur.shown(left, 'CHF')}, Passiven {cur.shown(right, 'CHF')}.", code="halt")
    return found


def _balance(y: Year, before: Optional[Year]) -> list[legal.Section]:
    now, then = balance_of(y), balance_of(before) if before else None
    out = []
    for title, parts in (("Aktiven", (dy.CURRENT, dy.FIXED)), ("Passiven", (dy.SHORT, dy.LONG, dy.OWN))):
        rows: list[Block] = [("row", "\t".join(["in CHF", clock.day(y.end), *([clock.day(before.end)] if before else [])]))]
        for part in parts:
            for word, chf in now[part].items():
                last = then[part][word] if then else None
                if chf or last:
                    rows.append(_row(word, *_pair(chf, last, before)))
            rows.append(_row(part, *_pair(sum(now[part].values(), ZERO), sum(then[part].values(), ZERO) if then else None, before), kind="sum"))
        total = [sum((sum(f[p].values(), ZERO) for p in parts), ZERO) for f in (now, then) if f]
        rows.append(_row(f"Total {title}", *total, kind="sum"))
        out.append(legal.Section(title=title, blocks=rows))
    return out


def _pair(now: Decimal, then: Optional[Decimal], before: Optional[Year]) -> list[Optional[Decimal]]:
    return [now, then or ZERO] if before else [now]


def _income(y: Year, before: Optional[Year]) -> legal.Section:
    now, then = dy.income_statement(y.result), dy.income_statement(before.result) if before else None
    rows: list[Block] = [("row", "\t".join(["in CHF", _span(y), _span(before)]))] if before else []
    sums, last = ZERO, ZERO
    marks = {"Bestandesänderungen angefangene Arbeiten": "Betrieblicher Ertrag", "Abschreibungen": "Betriebsergebnis",
             "Einmaliger und periodenfremder Aufwand und Ertrag": "Ergebnis vor Steuern"}
    for word, chf in now.items():
        old = then[word] if then else ZERO
        sums, last = sums + chf, last + old
        if chf or old:
            rows.append(_row(word, *_pair(chf, old, before)))
        if word in marks:
            rows.append(_row(marks[word], *_pair(sums, last, before), kind="sum"))
    rows.append(_row("Jahresgewinn" if sums >= 0 else "Jahresverlust", *_pair(sums, last, before), kind="sum"))
    return legal.Section(title=f"Erfolgsrechnung {_span(y)}", blocks=rows)


def _span(y: Year) -> str:
    start = y.company.first_year_start if y.year == y.years[0] and y.company.first_year_start else None
    return f"{clock.day(start)} bis {clock.day(y.end)}" if start else str(y.year)


def _notes(y: Year, before: Optional[Year]) -> list[legal.Section]:
    """Der Anhang: Grundsätze, Angaben nach OR 959c, Aufschlüsselungen, Verwendung des Gewinns."""
    n, info = y.notes, []
    info.append(("li", f"Rechtsform und Sitz: {sites.legal_name(y.company)}, {y.company.city or ''}."))
    info.append(("li", f"Vollzeitstellen im Jahresdurchschnitt: {dy.STAFF[n['staff']]}."))
    info.append(("li", "Auf eine Revisionsstelle wird verzichtet (OR 727a Abs. 2)." if n["audit"] else
                 "Eine Revisionsstelle prüft die Jahresrechnung eingeschränkt (OR 727a)."))
    for key, q in dy.QUESTIONS.items():
        got = n["answers"][key]
        info.append(("li", f"{q.word}: {got['text'].strip() if got['yes'] else 'keine'}"))
    rest, sellers = -y.saldo.get(242, ZERO), {t.seller for t in getattr(y.book, "bought", {}).values()}
    if rest > 0:
        info.append(("li", f"Noch geschuldeter Kaufpreis des Betriebs, Verkauf durch {', '.join(sorted(sellers))}: {cur.shown(rest, 'CHF')}"))
    gone = [e for e in y.entries if e.item == dy.RATE]
    if gone:
        info.append(("li", f"Kurs am Bilanzstichtag: {gone[0].data['extra']} CHF je EUR ({gone[0].reason})."))
    owed = [("li", f"{ac.ACCOUNTS[a].name}: {cur.shown(abs(y.saldo.get(a, ZERO)), 'CHF')}"
                   + (f" (Vorjahr {cur.shown(abs(before.saldo.get(a, ZERO)), 'CHF')})" if before else ""))
            for a in (112, 226, 243) if y.saldo.get(a) or (before and before.saldo.get(a))]
    if owed:
        info.append(("p", "Forderungen und Verbindlichkeiten gegenüber Beteiligten und Organen:"))
        info += owed
    kept = dy.reserve_of(y.profit, y.saldo)
    carried = -y.saldo.get(ac.CARRIED, ZERO)
    use = [_row("Vortrag aus dem Vorjahr", carried), _row("Jahresergebnis", y.profit), _row("In die gesetzliche Gewinnreserve", -kept),
           _row("Vortrag auf neue Rechnung", carried + y.profit - kept, kind="sum")]
    return [legal.Section(title="Anhang: Grundsätze", blocks=[("li", p) for p in dy.PRINCIPLES]),
            legal.Section(title="Anhang: Angaben", blocks=info),
            legal.Section(title="Antrag: Verwendung des Bilanzergebnisses", blocks=use)]


def accounts(y: Year, actor: UserProfile, n: int = 1) -> str:
    """►►► **Die Jahresrechnung** – Bilanz, Erfolgsrechnung, Anhang, ein Block zum Unterschreiben von Hand. ◄◄◄"""
    before = previous(y)
    w = a4.Writing(word="Jahresrechnung", title=f"{sites.legal_name(y.company)}, Geschäftsjahr {_span(y)}" + (f" (Fassung {n})" if n > 1 else ""), day=clock.day(clock.today()),
                   intro=[], sections=[*_balance(y, before), _income(y, before), *_notes(y, before)])
    return a4.written(w, sender=legal.sender_line(legal.values_of(y.company)), signers=[a4.Sign(
        object_id=actor.object_id, name=actor.display_name or actor.email or "", party="Geschäftsführung und Rechnungslegung", firm="")])


def inventory(y: Year, actor: UserProfile, n: int = 1) -> str:
    """►► **Das Inventar am Bilanzstichtag** (OR 958c Abs. 2): Lager, angefangene Aufträge, offene Rechnungen, Anlagen. ◄◄"""
    book, sections = y.book, []
    for key in (dy.STOCK, dy.WIP):
        entry, proposal = y.entry(key), y.proposals[key]
        rows = [_row(words_of(r.text, r.object_id), r.amount) for r in proposal.rows or []]
        if entry is not None and entry.amount != proposal.amount:
            rows.append(_row(f"Unterschied: {entry.reason}", entry.amount - (proposal.amount or ZERO)))
        rows.append(_row("Total", entry.amount if entry is not None else ZERO, kind="sum"))
        sections.append(legal.Section(title=dy.ITEMS[key].word, blocks=rows))
        if key == dy.STOCK:
            sections += _unvalued(y)
    names: dict[str, list[Block]] = {"Offene Rechnungen von Kunden": [], "Offene Rechnungen von Lieferanten": []}
    sums = dict.fromkeys(names, ZERO)
    for s in book.open_at(y.month):
        v = book.vouchers[s.voucher]
        if s.chf:
            word = "Offene Rechnungen von Kunden" if v.direction == "in" else "Offene Rechnungen von Lieferanten"
            last = next(e for e in reversed(book.events) if e.voucher_id == v.id and e.period <= y.month)
            about = book.about[f"e{last.id}"] if f"e{last.id}" in book.about else None
            names[word].append(_row(words_of(about.text if about else "", about.object_id if about else None), s.chf))
            sums[word] += s.chf
    sections += [legal.Section(title=word, blocks=[*rows, _row("Total", sums[word], kind="sum")]) for word, rows in names.items() if rows]
    held = assets.register(y.db, actor, y.nr, y.end)
    if held["rows"]:
        sections.append(legal.Section(title="Anlagen (Buchwert)", blocks=[
            *(_row(words_of(r["name"], r["piece"]), r["book_value"]) for r in held["rows"]), _row("Total", held["book_value"], kind="sum")]))
    w = a4.Writing(word="Inventar", title=f"{sites.legal_name(y.company)}, Inventar per {clock.day(y.end)} in CHF" + (f" (Fassung {n})" if n > 1 else ""),
                   day=clock.day(clock.today()), sections=sections)
    return a4.written(w, sender=legal.sender_line(legal.values_of(y.company)), signers=[])


def _unvalued(y: Year) -> list[legal.Section]:
    """Was da ist und keinen Wert trägt: ohne Einkaufspreis, und was anderen gehört – mit Namen."""
    def line(i: Item, more: str = "") -> Block:
        parts = [f"{i.rest.normalize():f} {i.unit}".strip(), *([f"Los {i.lot}"] if i.lot else []), *([more] if more else [])]
        return _row(words_of(f"{i.name}, {', '.join(parts)}", i.object_id))
    without = [line(i) for i in y.inventory.stock if i.value is None]
    foreign = [line(i, f"gehört {i.owner}") for i in y.inventory.foreign]
    return [legal.Section(title=t, blocks=rows) for t, rows in (
        ("Ohne Einkaufspreis, nicht bewertet", without), ("Eigentum anderer, nicht bewertet", foreign)) if rows]


def words_of(text: str, object_id: Optional[int]) -> str:
    """Nummer und Text, ohne Tabulator – der trennt die Spalten."""
    return " ".join((f"{objects.obj_nr(object_id)} {text}" if object_id else text).split())

