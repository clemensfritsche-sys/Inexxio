"""►►► **Die Dokumente eines Belegs – so wie sie hinausgehen.** ◄◄◄

Bei jedem Schritt, den die Partei sehen soll (Offerte, Auftragsbestätigung, Rechnung,
Quittung, Stornierung, Gutschrift, Mahnung), entsteht **ein Dokument**: das Papier aus der
einen Vorlage (``services/a4``), eingefroren in der Ablage (Pflichtfeld ``voucher.doc``,
10 Jahre; was es ist, steht in ``facts``), **ausgestellt mit der Freigabe** (die
Partei steht in ``facts.party``) und **eine Mail** über das Postfach der Gesellschaft, mit dem Link
dieser Mail (``services/mail_link``, Seite ``/dokument``) – ausser der Mensch wählt beim Freigeben
«Nur ablegen» (``issue(mail=False)``: kein Link). Die Mail steht im Verlauf der Person, des
Auftrags und des Papiers wie jede andere.

Nur, wo **wir** den Beleg stellen (``Direction.collects``): eine Lieferantenrechnung schreibt
niemand für den Lieferanten.

Ohne verbundenes Postfach wird die Mail **nur erfasst** – wie jede andere Mail des Hauses
(``docs/gmail-setup.md``); das Papier und der Link der Mail gibt es trotzdem.
"""

import logging
from decimal import Decimal
from dataclasses import dataclass
from html import escape
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import communication as dc
from ..domain import currency as cur
from ..domain import incoterms as inc
from ..domain import voucher as vo
from ..models import Document, DocumentRef, Message, Order, UserProfile, Voucher
from . import address, a4, legal, mail_link, people, sites
from . import voucher as vs
from . import voucher_actions as va
from . import voucher_head as vh
from . import voucher_money as vm
from .voucher_input import our_number
from ..domain.errors import Conflict
from ..domain import policy

log = logging.getLogger(__name__)

#: Eine Anschrift im Inland trägt kein Land – wie auf jedem Schweizer Brief.
HOME_LINES = ("CH", "Schweiz")

#: Die Stationen, wie die Partei sie liest – wer dran ist und was geschieht.
WAY = (("Sie", "Offerte", "Sie prüfen die Positionen und nehmen die Offerte an."),
       ("Wir", "Auftragsbestätigung", "Wir bestätigen Ihren Auftrag und liefern termingerecht."),
       ("Sie", "Rechnung", "Sie bezahlen bequem mit Karte oder mit der QR-Rechnung."),
       ("Erledigt", "Bezahlt", "Alles beglichen. Die Quittung bleibt hier abrufbar."))

def _money(value: Optional[Decimal], code: str) -> str:
    """Ein Betrag auf dem Papier (``currency.shown``); nichts → leer."""
    return "" if value is None else cur.shown(value, code)


def _days_word(days: Optional[int], *, lead: bool) -> str:
    if days is None:
        return "–"
    names = dict(vo.LEAD_TERMS if lead else vo.PAYMENT_TERMS)
    if days in names:
        return names[days]
    return f"{days} Tage ab Bestellung" if lead else f"{days} Tage netto"


# ---------------------------------------------------------------------------
# Das Papier
# ---------------------------------------------------------------------------

def build(db: Session, *, row: Voucher, kind: str, party: int,
          actor: Optional[UserProfile] = None, level: Optional[int] = None) -> a4.Doc:
    """►►► **Was auf dem Papier steht** – aus dem Beleg, an einer Stelle. ◄◄◄"""
    order = db.query(Order).filter(Order.id == row.order_id).first()
    head = vh.document_head(db, row, won=True, party_id=party)
    ours, theirs = (head["supplier"], head["customer"])
    company = vh.issuer_company(db, row)
    seat = address.of_company(company) if company is not None else {}
    sender = " · ".join(x for x in (sites.legal_name(company) or "", seat.get("street1") or "",
                                    " ".join(y for y in (seat.get("zip"), seat.get("city"))
                                             if y), ours.get("uid") or "") if x and x != "—")
    to = [theirs.get("name") or "", theirs.get("attn") or "",
          *[x for x in (theirs.get("address") or []) if x not in HOME_LINES]]
    word = vo.document_word(kind, level, amount=row.amount)
    doc = a4.Doc(
        word=word, number=_number(row, kind, order), to=to, day=clock.day(clock.today()),
        facts=_facts(db, row, kind, party, actor, theirs),
        currency=row.currency, sender=sender,
        terms_of=legal.text_of(db, company, legal.AGB),
    )
    if kind == vo.REMINDER_DOC:
        _reminder(db, row, doc, level or 1)
    else:
        _lines(db, row, kind, doc)
        doc.terms = _terms(db, row, theirs, kind)
        doc.after = _after(db, row, kind, party)
    if kind in (vo.INVOICE_DOC, vo.REMINDER_DOC):
        doc.payslip = _payslip(db, row, theirs)
    return doc


def _storno_credit(row: Voucher, kind: str) -> bool:
    """Die Gutschrift, die ein Storno nach der Rechnung von selbst stellt."""
    return kind == vo.CREDIT_DOC and row.stage == vo.CANCELLED


def _number(row: Voucher, kind: str, order: Optional[Order]) -> str:
    """Die Nummer auf dem Papier: **die Nummer des Belegs** (``<Auftrag>-<n>``, gezogen mit dem
    ersten Papier, ``issue``) – Offerte, AB, Rechnung, Quittung, Mahnung tragen dieselbe; eine
    Gutschrift ihre eigene. Ohne Nummer (Vorschau ohne Lauf) die des Auftrags."""
    if kind == vo.CREDIT_DOC and row.credit_number:
        return row.credit_number
    if row.number:
        return row.number
    return str(order.object_id) if order is not None else str(row.id)


def _facts(db: Session, row: Voucher, kind: str, party: int,
           actor: Optional[UserProfile], theirs: dict[str, Any]) -> list[tuple[str, str]]:
    # Nummer und Datum stehen im Kopf jeder Seite (``a4._head``), nicht noch einmal hier.
    facts: list[tuple[str, str]] = []
    if kind == vo.OFFER_DOC and vs.valid_until(db, row):
        facts.append(("Gültig bis", clock.day(vs.valid_until(db, row))))
    if row.agreed_on and kind != vo.OFFER_DOC:
        facts.append(("Bestellt", clock.day(row.agreed_on)))
    if row.billed_on and vo.PAPERS[kind].billed:
        facts.append(("Leistungsdatum", clock.day(row.service_date)))
        if row.due_on and kind != vo.CREDIT_DOC:
            facts.append(("Zahlbar bis", clock.day(row.due_on)))
    target = vs.corrects(db, row)
    if kind == vo.CREDIT_DOC and (target is not None or row.billed_on):
        ref = target if target is not None else row
        facts.append(("Zu Rechnung", f"{escape(ref.number or '')} vom {clock.day(ref.billed_on)}"))
    who = actor.display_name if policy.is_staff(actor) else None
    if who:
        facts.append(("Ihr Kontakt", escape(who)))
    if theirs.get("uid"):
        facts.append(("Ihre UID", escape(theirs["uid"])))
    if kind == vo.RECEIPT_DOC:
        facts.append(("Status", '<span class="ok">bezahlt</span>'))
    if kind in (vo.STORNO_DOC,) or _storno_credit(row, kind):
        facts.append(("Status", '<span class="bad">storniert</span>'))
    return facts


def _lines(db: Session, row: Voucher, kind: str, doc: a4.Doc) -> None:
    """Positionen, Summe und Steuer. ►► **Weg bleibt nur der Teilbetrag null** ◄◄ (eine
    Position, die auf einer *anderen* Rechnung steht); eine Position mit Preis 0 – Geschenk,
    Gratis-Ersatzteil – steht darauf: was geliefert wird, muss das Papier nennen (B53). Bei
    einer Ausfuhr je Ware dazu Zolltarif, Ursprung und Gewicht – sie stehen sonst nirgends."""
    code = row.currency
    serials = vs.serials_of(db, row)
    customs = vh.is_export(db, row)
    for ln in vh.embed_lines(db, row):
        if ln["price"] is None:
            continue
        full = vo.line_net({"quantity": ln["quantity"], "price": ln["price"]}, code)
        net = vo.line_net({"quantity": ln["quantity"], "price": ln["price"],
                           "part": ln["part"]}, code)
        if net == 0 and full != 0:
            continue
        sub = [escape(ln["text"])] if ln.get("text") else []
        if ln.get("article_object_id"):
            sub.append(f"Art. {ln['article_object_id']}")
        # **Welches Stück** – die Seriennummer (Instanznummer) steht auf jedem Dokument.
        numbers = serials.get(ln.get("article_id")) or []
        if numbers:
            word = "Seriennummer" if len(numbers) == 1 else "Seriennummern"
            sub.append(f"{word} {', '.join(str(n) for n in numbers)}")
        if customs and not ln.get("is_service"):
            sub.extend(escape(f"{word} {ln[key]}{unit}") for word, key, unit in (
                ("Zolltarif", "hs_code", ""), ("Ursprung", "origin_country", ""),
                ("Gewicht", "weight_kg", " kg")) if ln.get(key))
        # **Ohne Preis über die Grenze** (T3 Nr. 34): der Wert für den Zoll steht an der Position.
        if ln.get("needs_customs") and ln.get("customs_value"):
            sub.append(escape(f"{vo.CUSTOMS_LABEL} {_money(Decimal(ln['customs_value']), code)}"
                              f" je Stück"))
        if ln["part"] is not None:
            sub.append(f'<span class="part">Teilbetrag {_money(net, code)} von '
                       f'{_money(full, code)}</span>')
        doc.lines.append(a4.Line(
            qty=str(ln["quantity"]), name=ln["article_name"] or "", sub=" · ".join(sub),
            price=_money(Decimal(ln["price"]), code), amount=_money(net, code)))
    if any(ln.get("needs_customs") for ln in vh.embed_lines(db, row)):
        doc.notes.append(vo.FREE_NOTE)
    if _storno_credit(row, kind):
        # **Der Storno schreibt nur gut, was Gutschriften nicht schon minderten.**
        rows = vs.storno_split(db, row)
    elif row.billed_on and kind not in (vo.OFFER_DOC, vo.CONFIRM_DOC):
        rows = list(row.vat or [])
    else:
        rows = vo.vat_split(
            [x for x in vs.priced_dicts(db, row) if vo.line_net(x, code) != 0], code)
    totals = vo.totals(rows, code)
    doc.sums = [("Netto", _money(Decimal(totals["net"]), code))] + [
        (f"MWST {vo.vat_label(r.get('vat'))} {Decimal(r.get('rate') or 0):.1f} % auf "
         f"{_money(Decimal(r['net']), code)}", _money(Decimal(r["tax"]), code)) for r in rows]
    doc.notes = [r["note"] for r in rows if r.get("note")] + doc.notes
    doc.total = _money(Decimal(totals["gross"]), code)
    if vo.is_proforma(kind, row.amount):
        # **Die Proforma-Rechnung**: zu bezahlen ist nichts; die Summe unten ist der Wert für den
        # Zoll (je Stück × Menge), der Satz «ohne Berechnung» steht schon bei den Notizen.
        doc.sums = [(vo.PROFORMA_DUE, doc.total)]
        doc.total_label = vo.PROFORMA_TOTAL
        doc.total = _money(sum((Decimal(ln["customs_value"]) * ln["quantity"]
                                for ln in vh.embed_lines(db, row)
                                if ln.get("needs_customs") and ln.get("customs_value")),
                               Decimal("0")), code)


def _terms(db: Session, row: Voucher, theirs: dict[str, Any],
           kind: str) -> list[tuple[str, str]]:
    from ..domain import loop as dl
    from ..domain import order_date
    from . import loop
    out = [("Zahlungsfrist", _days_word(vs.due_days_of(db, row), lead=False)),
           ("Lieferfrist", _days_word(vs.lead_days_of(db, row), lead=True))]
    if vo.is_proforma(kind, row.amount):
        out = out[1:]   # nichts ist geschuldet – keine Zahlungsfrist
    order = db.query(Order).filter(Order.id == row.order_id).first()
    # **Das Datum des Auftrags** auf Offerte und Zusage – gespeichert ist es nur am Auftrag.
    if order is not None and order.date_on and kind in (vo.OFFER_DOC, vo.CONFIRM_DOC):
        out.append((order_date.paper(order.date_kind), clock.day(order.date_on)))
    # **Die Offerte nennt die Wiederholung** – wer zusagt, sagt zur Schlaufe zu (Wiederkehr O16).
    repeat = loop.settings(db, order) if order is not None else None
    if repeat is not None:
        out.append(("Wiederholung", escape(dl.sentence(repeat))))
    if row.incoterm and vh.has_goods(db, row):
        place = vh.incoterm_place_of(db, row)
        out.append(("Lieferbedingung",
                    f"{inc.sentence(row.incoterm, place)} (Incoterms 2020)"))
        ship = [x for x in (theirs.get("shipping") or []) if x not in HOME_LINES]
        if ship:
            out.append(("Lieferung an", ", ".join(ship)))
    return out


def _after(db: Session, row: Voucher, kind: str, party: int) -> str:
    """Was nach den Konditionen steht – je Art ein Satz oder die Zahlungen."""
    if kind == vo.CONFIRM_DOC and row.agreed_on:
        who = vs.named(db, [party])[0]["name"] if party else ""
        return (f'<p class="after">Angenommen am {clock.day(row.agreed_on)}'
                + (f" durch {escape(who)}" if who else "") + ".</p>")
    if kind == vo.STORNO_DOC:
        return f'<p class="after"><b>Storniert am {clock.day(row.cancelled_on or clock.today())}.</b></p>'
    if _storno_credit(row, kind):
        before = vs.credits_of(db, row)
        what = ("die ganze Rechnung" if before <= 0 else
                f"den Rest der Rechnung (abzüglich {_money(before, row.currency)} aus "
                f"früheren Gutschriften)")
        return (f'<p class="after"><b>Gutschrift über {what} {escape(row.number or "")}'
                f'</b> – storniert am {clock.day(row.cancelled_on or clock.today())}.</p>')
    if kind == vo.RECEIPT_DOC:
        code = row.currency
        rows = "".join(
            f'<span>{clock.day(e.booked_on)}</span><span>{escape(_entry_text(e))}</span>'
            f'<span class="num" style="text-align:right">{_money(e.amount, code)}</span>'
            for e in vs.entries_of(db, row))
        return (f'<div class="pays num"><span class="lbl" style="grid-column:1/-1;'
                f'margin-bottom:4px">Zahlungen</span>{rows}<span></span><span style="font-weight:'
                f'600">Offen</span><span style="text-align:right;font-weight:600">'
                f'{_money(vs.balance_of(db, row).open, code)}</span></div>')
    return ""


def _entry_text(e) -> str:
    if e.kind == vo.WRITEOFF:
        return f"Ausgebucht – {vo.reason_label(e.reason) or ''}".strip(" –")
    if e.kind == vo.TIP:
        return "Trinkgeld"
    return " · ".join(x for x in (vo.method_name(e.method) or "Zahlung",
                                  e.reference or "") if x)


def _reminder(db: Session, row: Voucher, doc: a4.Doc, level: int) -> None:
    code = row.currency
    money = vs.balance_of(db, row)
    doc.letter = "".join(f"<p>{escape(p)}</p>" for p in _reminder_text(db, row, level).split("\n\n"))
    doc.sums = [("Rechnung", _money(money.charged, code)),
                ("Bereits bezahlt", _money(money.paid + money.written_off, code))]
    doc.total_label = "Offen"
    doc.total = _money(money.open, code)


def _payslip(db: Session, row: Voucher, theirs: dict[str, Any]) -> Optional[a4.Payslip]:
    """►►► **Der Schweizer Zahlteil** – aus denselben QR-Daten wie die Auskunft
    (``voucher.transfer_of``), nur wo er gelten kann. ◄◄◄"""
    if not vs.inbound(row):
        return None
    t = vm.transfer_of(db, row)
    if t.problem:
        return None
    iban = t.iban or ""
    return a4.Payslip(
        iban=" ".join(iban[i:i + 4] for i in range(0, len(iban), 4)),
        creditor=[t.creditor.get("name") or "", t.creditor.get("street") or "",
                  " ".join(x for x in (t.creditor.get("zip"), t.creditor.get("city")) if x)],
        debtor=[x for x in (theirs.get("name"), *(theirs.get("address") or []))
                if x and x not in HOME_LINES],
        reference=" ".join(t.reference[i:i + 4] for i in range(0, len(t.reference), 4)),
        currency=row.currency, amount=_money(t.amount, row.currency).replace("'", " "),
        info=f"Rechnung {t.number}", qr_svg=t.qr)


# ---------------------------------------------------------------------------
# Ausgeben: einfrieren und mailen
# ---------------------------------------------------------------------------

def issue(db: Session, *, row: Voucher, kind: str, actor: Optional[UserProfile] = None,
          party_id: Optional[int] = None, level: Optional[int] = None, mail: bool = True
          ) -> Optional[vs.Paper]:
    """►►► **Ein Papier ausstellen** – einfrieren, und mit ``mail`` die Mail mit ihrem Link. ◄◄◄
    Nur, wo wir den Beleg stellen; ohne Adressaten (mehrere angefragt, niemand gewählt) gibt es
    keins.

    ``mail=False`` («Nur ablegen», gewählt beim Freigeben – ``voucher_input.mail_of``; die
    Wiederholung gibt es ausdrücklich mit): dasselbe Papier, dasselbe Dokument, ausgestellt –
    nur geht keine Mail hinaus, und es gibt keinen Link."""
    if not vo.of(row.direction).collects:
        return None
    party = party_id or vs.party_of(db, row) or vs.addressee_of(db, row)
    if party is None:
        return None
    # **Eine Nummer je Beleg ab dem ersten Papier** (Inhaber 07.12.2026): zwei Zahlungsmodule
    # im selben Auftrag sind -1 und -2, und die Offerte heisst wie die Rechnung, die aus ihr wird.
    # Dieselbe Zählung wie Rechnung und Gutschrift (``our_number``, unter der Sperre des Auftrags).
    if not row.number:
        row.number = our_number(db, row)
    doc = build(db, row=row, kind=kind, party=party, actor=actor, level=level)
    paper = _file(db, row=row, kind=kind, level=level, doc=doc, party=party, actor=actor)
    if mail:
        mail_paper(db, row=row, paper=paper, actor=actor)
    db.flush()
    return vs.paper_of(paper, mail_link.first_of(db, [paper.object_id]).get(paper.object_id))


def _reminder_text(db: Session, row: Voucher, level: Optional[int]) -> str:
    """**Der Satz einer Mahnung** – derselbe auf dem Papier und in der Mail: der offene Betrag
    und, bei der Erinnerung, der Tag, an dem sie fällig war."""
    open_ = _money(vs.balance_of(db, row).open, row.currency)
    return vo.REMINDER_LEADS[min(level or 1, len(vo.REMINDER_LEADS)) - 1].format(
        amount=f"{row.currency}\u00a0{open_}", due=clock.written(row.due_on))


def _file(db: Session, *, row: Voucher, kind: str, level: Optional[int], doc: a4.Doc,
          party: int, actor: Optional[UserProfile]):
    """►►► **Das Papier ist ein Dokument** – in der einen Ablage, im Pflichtfeld
    ``voucher.doc`` des Zahlungsmoduls (nie löschbar, 10 Jahre) und bei der Partei. ◄◄◄"""
    from . import documents
    order = db.query(Order).filter(Order.id == row.order_id).first()
    person = people.by_object_id(db, party)
    word = vo.document_word(kind, level, amount=row.amount)
    name = " · ".join(x for x in (doc.number, person.display_name if person else None) if x)
    refs = [documents.RefIn(object_id=order.object_id, part=f"step:{row.step_id}",
                            field="voucher.doc"),
            documents.RefIn(object_id=party)]
    paper, existed = documents.file(
        db, raw=a4.render(doc).encode("utf-8"), filename=f"{word} {doc.number}.html",
        mime="text/html", art=word, name=name or word, source="voucher", refs=refs,
        actor=actor if policy.is_staff(actor) else None,
        facts={"kind": kind, "number": doc.number, "level": level, "party": party,
               "total": doc.total or None, "currency": doc.currency,
               "agb": doc.terms_of.key if doc.terms_of else None})
    if existed:
        documents.add_refs(db, paper, refs)
    return paper


def paper_of(db: Session, rec: vs.Paper) -> str:
    """**Das Papier, wie es hinausging** – aus seinem Dokument."""
    from . import documents
    doc = db.query(Document).filter(Document.id == rec.document_id).first()
    raw = documents.raw_of(db, doc)
    return raw.decode("utf-8", "replace") if raw is not None else ""


@dataclass(frozen=True)
class Letter:
    """►► **Die Mail zu einem Papier**, wie sie hinausginge – Postfach, Partei, Betreff, Text,
    das Wort des Knopfs. Dieselbe für die gewöhnliche Mail (``mail_paper``) und den Entwurf an
    der Person (die Vorschau, ``preview``). ◄◄"""
    channel: str
    party: int
    name: str
    subject: str
    body: str
    word: str


def letter(db: Session, *, row: Voucher, paper: Document) -> Optional[Letter]:
    """Die Mail zu ``paper`` – aus seinen Angaben (``facts``); ohne Postfach oder Partei keine."""
    facts = paper.facts or {}
    company = vh.issuer_company(db, row)
    party = int(facts.get("party") or 0)
    person = people.by_object_id(db, party) if party else None
    if company is None or not getattr(company, "object_id", None) or person is None:
        return None
    kind, level, number = str(facts.get("kind") or ""), facts.get("level"), facts.get("number")
    kind_of = vo.paper_kind(kind, row.amount)
    if kind == vo.REMINDER_DOC:
        title = f"{vo.remind_word(level or 1)} zur Rechnung {number}"
        lead = _reminder_text(db, row, level)
    else:
        title = f"{kind_of.subject} {number}"
        lead = _lead(db, row, kind, kind_of.lead, facts)
    return Letter(channel=dc.company(company.object_id), party=party,
                  name=person.display_name or person.email or str(party), subject=title,
                  body=f"{dc.greeting(person.display_name)}\n\n{lead}", word=kind_of.word)


def mail_paper(db: Session, *, row: Voucher, paper: Document,
               actor: Optional[UserProfile]) -> Optional[Message]:
    """**Die gewöhnliche Mail zum Papier** – über das Postfach der Gesellschaft, im Verlauf der
    Person, des Auftrags und des Papiers (``outbox.deliver``), mit ihrem Link. Ohne Mensch, der
    sie verfasst: die Wiederholung, die Partei auf ihrer Seite, die zweite Partei einer Offerte."""
    from . import outbox
    mail = letter(db, row=row, paper=paper)
    if mail is None:
        return None
    order = db.query(Order).filter(Order.id == row.order_id).first()
    return outbox.deliver(db, channel=mail.channel, to=[mail.party], subject=mail.subject,
                          lead=mail.body, author=actor, documents=[paper], word=mail.word,
                          about=[order.object_id] if order is not None else [])


def _lead(db: Session, row: Voucher, kind: str, lead: str, facts: dict[str, Any]) -> str:
    """►► **Der Satz der Mail – Preise nur, wo man zahlt** (Inhaber 10.12.2026): keine Liste, keine
    Tabelle, ein Satz wie in einem Brief. Die Offerte nennt, bis wann sie gilt (die Preise gelten
    mit ihrem Dokument), die AB den Termin, Rechnung, Quittung und Gutschrift den Betrag. ◄◄"""
    from ..domain import order_date
    until = vs.valid_until(db, row) if kind == vo.OFFER_DOC else None
    order = db.query(Order).filter(Order.id == row.order_id).first()
    date = ""
    if kind == vo.CONFIRM_DOC and order is not None and order.date_on:
        date = (f" Wir beginnen voraussichtlich ab {clock.written(order.date_on)}."
                if order.date_kind == order_date.FROM
                else f" Geliefert wird voraussichtlich bis {clock.written(order.date_on)}.")
    pays = kind == vo.INVOICE_DOC and not vo.is_proforma(kind, row.amount)
    sum_ = kind in (vo.RECEIPT_DOC, vo.CREDIT_DOC) or pays
    return lead.format(
        until=f", sie gilt bis {clock.written(until)}" if until else "",
        date=date,
        amount=(f" über {facts.get('currency') or row.currency}\u00a0{facts['total']}"
                if sum_ and facts.get("total") else ""),
        due=f", zahlbar bis {clock.written(row.due_on)}" if pays and row.due_on else "")


def preview(db: Session, *, order: Order, step: Any, action: str, payload: dict[str, Any],
            actor: Optional[UserProfile]) -> list[dict[str, Any]]:
    """►►► **Vorschau: was diese Handlung hinausgäbe – ohne dass etwas geschieht.** ◄◄◄

    Dieselbe Handlung (``voucher_actions.apply``) läuft in einem Savepoint, die entstandenen Papiere
    werden gelesen, dann wird alles zurückgerollt – es gibt keine zweite Druckstelle, die vom
    echten Papier abweichen könnte. Mails gehen ohnehin erst nach dem Festschreiben."""
    row = vs.of_step(db, step.id)
    before = {d.id for d in vs.documents_of(db, row)}
    from . import attachments
    sp = db.begin_nested()
    try:
        with attachments.in_database():       # zurückgerollt: nichts in den Bucket
            va.apply(db, order=order, step=step, action=action, payload=payload, actor=actor)
            db.flush()
            after = vs.of_step(db, step.id)
            out = []
            for d in vs.documents_of(db, after):
                if d.id in before:
                    continue
                mail = letter(db, row=after, paper=db.get(Document, d.document_id))
                out.append({"word": vo.document_word(d.kind, d.level, amount=after.amount),
                            "number": d.number, "html": paper_of(db, d),
                            "mail": None if mail is None else {
                                "channel": mail.channel, "party": mail.party, "name": mail.name,
                                "subject": mail.subject, "body": mail.body}})
            return out
    finally:
        sp.rollback()
        db.expire_all()


# ---------------------------------------------------------------------------
# Die Seite der Partei – ein Papier über seinen Link, ohne Anmeldung (``/dokument``)
# ---------------------------------------------------------------------------

def deal_of(db: Session, doc: Document) -> Optional[tuple[Voucher, vs.Paper]]:
    """►► **Ist das Dokument ein Papier eines Belegs?** – dann der Beleg und das Papier, sonst
    ``None``. Erkannt am Pflichtfeld ``voucher.doc`` (``step:<Modul>``), nicht an einer eigenen
    Tabelle. Wer zustimmen darf, sagt die Partei des Papiers (``facts.party``), nicht der
    Link. ◄◄"""
    ref = (db.query(DocumentRef)
           .filter(DocumentRef.document_id == doc.id,
                   DocumentRef.field == "voucher.doc", DocumentRef.is_active.is_(True))
           .first())
    kind, _, step = (ref.part or "").partition(":") if ref is not None else ("", "", "")
    if kind != "step" or not step.isdigit():
        return None
    row = db.query(Voucher).filter(Voucher.step_id == int(step)).first()
    if row is None:
        return None
    paper = next((p for p in vs.documents_of(db, row) if p.id == doc.id), None)
    return (row, paper) if paper is not None else None


def party_user(db: Session, rec: vs.Paper) -> Optional[UserProfile]:
    """**Wer den Link hat, handelt als die Partei, an die das Papier ging** – dieselben
    Verben wie im ERP, dieselbe Antwort von ``can``."""
    return (people.by_object_id(db, rec.party_id)
            if rec.party_id is not None else None)


#: Was die Partei auf der Seite tun kann – und welches Verb des Belegs es ist.
PUBLIC_VERBS = {"agree": "agree", "reject": "decline"}


def public_view(db: Session, row: Voucher, rec: vs.Paper,
                person: Optional[int] = None) -> dict[str, Any]:
    """►►► **Was die Seite zu einem Papier zeigt** – das eingefrorene Papier, der Weg, die
    Handlungen (aus ``can``, als die Partei) und, wo nötig, ein Satz. ◄◄◄

    **Ein überholter Link** (eine neuere Offerte an dieselbe Partei) zeigt sein Papier mit
    «nicht mehr gültig» und dem Link zur aktuellen Fassung – angenommen werden kann nur
    sie. Ist der Beleg weiter, zeigt ein alter Link das neueste Papier.

    **Zustimmen und ablehnen nur die Partei** (``person`` = wer auf der Seite ist); **bezahlen
    jeder**, der den Link hat.
    """
    newest = [d for d in vs.documents_of(db, row)
              if d.party_id == rec.party_id and d.kind != vo.REMINDER_DOC]
    latest = newest[-1] if newest else rec
    note, shown = None, rec
    if latest.id != rec.id:
        if rec.kind == vo.OFFER_DOC and latest.kind == vo.OFFER_DOC:
            note = {"kind": "outdated", "title": "Diese Fassung ist nicht mehr gültig.",
                    "text": (f"Wir haben die Offerte am "
                             f"{clock.day(latest.created_at)} "
                             f"überarbeitet. Angenommen werden kann nur die aktuelle Fassung."),
                    "link": mail_link.url(latest.token) if latest.token else None}
        else:
            shown = latest
    viewer = party_user(db, rec)
    allowed = va.can(db, row, viewer) if viewer is not None else []
    actions: list[str] = []
    current = note is None and shown.id == latest.id
    if current and shown.kind == vo.OFFER_DOC:
        if person is not None and person == rec.party_id:
            actions += [a for a, verb in PUBLIC_VERBS.items() if verb in allowed]
    if current and "pay_online" in allowed:
        actions.append("pay_online")
    if row.stage == vo.OFFER and vs.expired(db, row) and shown.kind == vo.OFFER_DOC:
        company = vh.issuer_company(db, row)
        phone = getattr(company, "phone", None)
        note = note or {"kind": "expired", "title": "Diese Offerte ist abgelaufen.",
                        "text": (f"Sie war {vs.valid_days_of(row)} Tage gültig. Gerne erneuern "
                                 f"wir sie für Sie – rufen Sie uns an"
                                 + (f" unter {phone}" if phone else "")
                                 + " oder antworten Sie auf unsere Mail."),
                        "link": None}
    gone = _gone_for(db, row, rec.party_id)
    if gone:
        note = {"kind": "cancelled", "title": gone[0], "text": gone[1], "link": None}
        actions = []
    # Eine Proforma-Rechnung wurde nie bezahlt – sie bleibt, was sie ist.
    paid = (vh.is_done(db, row) and shown.kind in (vo.INVOICE_DOC, vo.RECEIPT_DOC)
            and not vo.is_proforma(shown.kind, row.amount))
    word = "Bezahlt" if paid else vo.document_word(shown.kind, shown.level, amount=row.amount)
    money = vs.balance_of(db, row)
    return {
        "kind": shown.kind, "word": word, "number": shown.number,
        "html": paper_of(db, shown), "note": note, "actions": actions,
        "stations": _stations(db, row, closed=bool(gone)),
        "open": cur.money(money.open, row.currency) if money.open > 0 else None,
        "currency": row.currency,
        "agb": shown.agb,
    }


def _gone_for(db: Session, row: Voucher, party: Optional[int]) -> Optional[tuple[str, str]]:
    """►►► **Ist der Vorgang für diese Partei vorbei?** – EINE Regel für zwei Fälle. ◄◄◄

    Storniert ist er für alle. Hat eine **andere** Partei den Zuschlag, ist er für diese
    ebenso zu Ende: sie sieht ihr Papier, aber nicht, wie es mit der anderen weitergeht –
    ihr Weg steht wie bei einem Storno.
    """
    if row.stage == vo.CANCELLED:
        return ("Storniert.", "Dieser Vorgang ist storniert.")
    winner = vs.party_of(db, row) if row.stage != vo.OFFER else None
    if winner is not None and party is not None and winner != party:
        return ("Nicht mehr offen.",
                "Dieser Vorgang ist für Sie abgeschlossen – er ging an eine andere Partei.")
    return None


def _stations(db: Session, row: Voucher, *, closed: bool = False) -> list[dict[str, Any]]:
    """Der Weg – erledigte Stationen, die aktuelle, die kommenden. Ist der Vorgang für den
    Betrachter vorbei (``_gone_for``), steht er still wie bei einem Storno."""
    if vh.is_done(db, row):
        at = 4
    elif row.stage == vo.BILLED:
        at = 2
    elif row.stage == vo.AGREED:
        at = 1
    else:
        at = 0
    if closed:
        at = -1
    return [{"who": w, "title": t, "text": x,
             "state": "done" if (at == 4 or i < at) else ("active" if i == at else "ahead")}
            for i, (w, t, x) in enumerate(WAY)]


def public_act(db: Session, row: Voucher, rec: vs.Paper, action: str,
               person: Optional[int]) -> None:
    """**Annehmen oder ablehnen – als die Partei**, über dieselbe Tür wie im ERP
    (``voucher_actions.apply``). Nur am aktuellen Papier; ``can`` entscheidet."""
    from ..models import ProcessStep
    view = public_view(db, row, rec, person)
    if action not in view["actions"] or action not in PUBLIC_VERBS:
        raise Conflict("Das geht hier nicht mehr – laden Sie die Seite neu, sie zeigt den aktuellen Stand.")
    order = db.query(Order).filter(Order.id == row.order_id).first()
    step = db.query(ProcessStep).filter(ProcessStep.id == row.step_id).first()
    va.apply(db, order=order, step=step, action=PUBLIC_VERBS[action],
             payload={"party": rec.party_id}, actor=party_user(db, rec))
