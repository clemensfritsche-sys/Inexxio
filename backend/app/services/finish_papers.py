"""►►► **Die Papiere des Schlusses** (Neubau E13; Zielbild R43, R48; Entscheide S4–S6). ◄◄◄

Drei Papiere, je ein A4 aus derselben Vorlage (``a4.written``), freigegeben vom Menschen («… erstellen»), als
Dokument im Pflichtfeld – von Hand legt sie niemand ab:

* **Lieferschein** (``order.delivery``, Teil ``order:delivery-<n>``): die gut zum Kunden abgeschlossenen Stücke dieses
  Auftrags, die auf keinem Lieferschein stehen – Nummer, Artikel «Nr-n», Name, Los, Inhalt, Lieferdatum.
* **Prüfprotokoll** (``order.protocol``, Teil ``order:protocol-<n>``): je Stück, das durch ist, sein eigenes, auch am Stück –
  die Schritte mit wer und wann, die Antworten mit Werten und Urteil, Abweichungen und Befunde (ISO 9001 8.7), dazu
  «gültig bis», wenn eines gesetzt ist. Welches gilt, sagt ``protocols_that_count``. Verlangt die Vorlage es
  (``finish.papers``), geht kein Stück ohne es zum Kunden (T6).
* **Konformitätserklärung** (``piece.conformity``, am Stück, Teil ``piece:conformity-<n>``): feste Sätze nach der
  Verordnung (EU) 2023/1230, Anhang V Teil A, gefüllt aus der Mappe des Stücks (``services/conformity``) – nie von der KI
  geschrieben. Erst, wenn in der Mappe nichts mehr fehlt; ein Block für die Person der Gesellschaft
  (``company_settings.conformity_signer_object_id``, leer = der Admin) mit ihrer Funktion. Gilt nur unterschrieben, auf
  genau diesem Papier, und nur für die Mappe, aus der sie entstand (Prüfsumme). Nie für ein Muster (R27), nie für ein
  Stück, das nicht durch ist (R43). Verlangt wird sie von der Vorlage (``finish.papers``), von einem Prüfpunkt Ja/Nein mit
  ``paper_if`` (R48) oder von der Mappe selbst, sobald das Stück eingeordnet ist.

**Die Sprache**: Lieferschein und Prüfprotokoll sprechen die des Belegs (``language_for``), die Erklärung die gewählte, sonst Deutsch.
Übersetzt sind nur die festen Sätze (``domain/tongue``); was jemand eintrug (Schritte, Gründe, Angaben, Normen), steht, wie es ist.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import clock, locks, reading
from ..domain import checks as dc
from ..domain import conformity as dk
from ..domain import steps as ds
from ..domain import policy
from ..domain import template as tpl
from ..domain import tongue
from ..domain.errors import Invalid, NotFound
from ..domain.tongue import say
from ..domain.words import joined
from ..models import CheckAnswer, CompanySettings, Document, DocumentRef, Order, OrderDeviation, Piece, StepFact, UserProfile
from . import conformity, documents, objects, people, pieces, sites

DELIVERY_FIELD, PROTOCOL_FIELD, CONFORMITY_FIELD = "order.delivery", "order.protocol", "piece.conformity"
DELIVERY_ART, PROTOCOL_ART, CONFORMITY_ART = "Lieferschein", "Prüfprotokoll", "Konformitätserklärung"
#: Die Stelle am Dokument (``data-todo``) – die Liste der Unterschriften.
SIGN_PART = "unterschriften"
_PARTS = {DELIVERY_FIELD: "order:delivery", PROTOCOL_FIELD: "order:protocol", CONFORMITY_FIELD: "piece:conformity"}


@dataclass(frozen=True)
class Paper:
    """Ein Papier des Schlusses: Dokument, laufende Nummer, die Stücke darauf (``pieces.id``)."""

    doc: Document
    n: int
    pieces: list[int]


def papers_of(db: Session, object_id: int, field: str) -> list[Paper]:
    """Die Papiere eines Felds an einem Datensatz (Auftrag oder Stück), nicht gelöscht, das jüngste zuletzt."""
    return _papers(db, [object_id], field).get(object_id, [])


def _papers(db: Session, at: Iterable[int], field: str) -> dict[int, list[Paper]]:
    rows = (db.query(Document, DocumentRef.part, DocumentRef.object_id)
            .join(DocumentRef, DocumentRef.document_id == Document.id)
            .filter(DocumentRef.object_id.in_(at), DocumentRef.field == field, DocumentRef.is_active.is_(True),
                    Document.deleted_at.is_(None)).order_by(DocumentRef.id).all())
    out: dict[int, list[Paper]] = {}
    for d, part, nr in rows:
        out.setdefault(nr, []).append(Paper(d, int((part or "-0").rsplit("-", 1)[-1]),
                                            [int(i) for i in (d.facts or {}).get("piece_ids", [])]))
    return out


def _count(db: Session, object_id: int, field: str) -> int:
    """Wie viele Papiere dieses Felds es je gab (auch gelöschte) – die nächste Nummer ist eins mehr."""
    return db.query(DocumentRef.id).filter(DocumentRef.object_id == object_id, DocumentRef.field == field).count()


def on_delivery(db: Session, order: Order) -> set[int]:
    """Die Stücke (``pieces.id``), die auf einem Lieferschein dieses Auftrags stehen."""
    return {p for paper in papers_of(db, order.object_id, DELIVERY_FIELD) for p in paper.pieces}


def _file(db: Session, actor: UserProfile, *, html: str, art: str, name: str, at: int, field: str, n: int,
          facts: dict[str, Any]) -> Document:
    doc, _ = documents.file(db, raw=html.encode("utf-8"), filename=f"{field.split('.')[-1]}-{at}-{n}.html",
                            mime="text/html", art=art, name=name, source="order", refs=[], actor=actor,
                            facts={**facts, "n": n})
    documents.set_field(db, document_object_id=doc.object_id, object_id=at, part=f"{_PARTS[field]}-{n}", field=field)
    return doc


def _again(n: int) -> str:
    """Das zweite, dritte … Papier derselben Art am selben Datensatz: « (2)»."""
    return f" ({n})" if n > 1 else ""


def _name(order: Order, n: int) -> str:
    """Wie das Dokument im ERP heisst – immer deutsch."""
    return f"Auftrag {objects.obj_nr(order.object_id)}{_again(n)}"


def _firm(db: Session, order: Order) -> Optional[CompanySettings]:
    return sites.by_object_id(db, order.company_object_id)


def _sender(firm: Optional[CompanySettings]) -> str:
    from . import legal
    return legal.sender_line(legal.values_of(firm)) if firm is not None else ""


def _article(db: Session, found: Piece) -> tuple[str, dict[str, Any]]:
    """«Nr-n Name» und der Inhalt der Fassung des Stücks."""
    from . import versions
    v = versions.by_n(db, found.article_object_id, found.version_n)
    label = objects.version_nr(found.article_object_id, found.version_n)
    return (f"{label} {v.name}" if v is not None and v.name else label), dict(v.content or {}) if v else {}


def language_for(db: Session, order: Order) -> str:
    """►► **Die Sprache der Papiere eines Auftrags** ◄◄ – die seines Belegs (``vouchers.language``); ohne Beleg oder Angabe Deutsch."""
    from . import money as beleg
    return tongue.of(getattr(beleg.voucher_of(db, order), "language", None))


def _piece_line(db: Session, found: Piece, day: Optional[Any] = None) -> str:
    art, content = _article(db, found)
    unit = content.get("unit") or ""
    bits = [say("Stück {nr}", nr=objects.obj_nr(found.object_id)), found.designation, art]
    if found.lot:
        bits.append(say("Los {lot}", lot=found.lot))
    whole = pieces.left_whole(db, [found])[found.id]
    if whole != 1 or unit not in ("", "C62"):
        bits.append(f"{whole.normalize():f} {unit}".strip())
    if day is not None:
        bits.append(say("geliefert {day}", day=clock.day(day)))
    return " | ".join(b for b in bits if b)


# ─── Lieferschein ───────────────────────────────────────────────────────────────────────────────────

def delivery_due(db: Session, order: Order) -> list[Piece]:
    """Die Stücke, die gut zum Kunden abgeschlossen sind und auf keinem Lieferschein stehen."""
    from . import finish
    done = finish.finished_customer(db, order)
    left = [i for i, d in done.items() if d.outcome == "good" and i not in on_delivery(db, order)]
    return db.query(Piece).filter(Piece.id.in_(left)).order_by(Piece.id).all() if left else []


def make_delivery(db: Session, actor: UserProfile, order: Order) -> Document:
    """►► **«Lieferschein erstellen»** – über die gelieferten Stücke, die auf keinem stehen. ◄◄"""
    from . import a4, finish, legal
    from . import money as beleg
    locks.xact(db, locks.STEP, order.object_id)
    rows = delivery_due(db, order)
    if not rows:
        raise Invalid("Kein gutes Stück ist zum Kunden abgeschlossen, das nicht schon auf einem Lieferschein steht.",
                      field="order")
    done = finish.finished_customer(db, order)
    firm = _firm(db, order)
    bill = beleg.billing(db, order)
    n = _count(db, order.object_id, DELIVERY_FIELD) + 1
    with tongue.speaking(language_for(db, order)):
        # Wohin es geht: Firma, z. H., Strasse, Ort der Lieferadresse – aufbereitet wie auf jedem Papier.
        to = beleg.addressee({**bill, "address": bill["delivery_address"]})
        w = a4.Writing(word=say("Lieferschein"), title=say("Auftrag {nr}", nr=objects.obj_nr(order.object_id)) + _again(n),
                       day=clock.day(clock.today()), intro=to,
                       sections=[legal.Section(title=say("Geliefert"), blocks=[("li", _piece_line(db, p, done[p.id].day))
                                                                               for p in rows])])
        html = a4.written(w, sender=_sender(firm), signers=[])
    return _file(db, actor, html=html, art=DELIVERY_ART, name=_name(order, n), at=order.object_id, field=DELIVERY_FIELD, n=n,
                 facts={"piece_ids": [p.id for p in rows]})


# ─── Prüfprotokoll ──────────────────────────────────────────────────────────────────────────────────

def _through(db: Session, order: Order, got: Any) -> list[Piece]:
    """Die Stücke, die durch jeden Schritt sind und nicht gesperrt (ohne Befund ohne Nachweis)."""
    from ..domain import finish as dfin
    from . import finish, proofs
    found = proofs.findings(db, order, got)
    return [p for p in finish.steps_pieces(db, got) if not got.prog.blocked(p.id)
            and dfin.open_step(got.steps, got.prog, p.id) is None and not any(f.piece == p.id for f in found)]


def _protocol_blocks(db: Session, got: Any, found: Piece) -> list[tuple[str, str]]:
    from . import checking, steps
    facts = {f.id: f for f in got.facts}
    who = steps.names(db, {f.created_by for f in got.facts} | {a.created_by for a in got.answers})
    used = {a.tool_piece_id for a in got.answers if a.tool_piece_id}
    tools = {p.id: p.object_id for p in db.query(Piece).filter(Piece.id.in_(used))} if used else {}
    out: list[tuple[str, str]] = [("p", _piece_line(db, found))]
    line = got.prog.line_of(found.id)
    for n, step in line.items():
        fact, nr = facts.get(got.prog.done.get((found.id, n))), line.place(n)
        if fact is None:
            out.append(("li", f"{nr}. {step.get('what') or ''}: {say('nicht nötig')}"))
            continue
        out.append(("li", f"{nr}. {step.get('what') or ''}: {who.get(fact.created_by, '')} | "
                          f"{clock.day(clock.local_day(fact.created_at))}"))
        points = dc.of_step(step)
        for (f_id, j), a in got.prog.answers.items():
            if f_id != fact.id or j >= len(points):
                continue
            row = next((x for x in got.answers if x.id == a.id), None)
            out.append(("li", _answer_line(points[j], row, a.good, who.get(a.by, ""), tools)))
            if row is not None and checking.alone(points[j], row, got.prog.doers.get((found.id, n), set())):
                out[-1] = ("li", joined([out[-1][1], say("allein geprüft, Grund: {why}", why=row.reason)]))
    for d in got.devs:
        if d.piece_id in (None, found.id) and d.kind in ("early", "drop", "skip", "other", "proof", "added") \
                and (d.step is None or d.step in line):
            at = say("Schritt {n}", n=line.place(d.step)) if d.step else None
            out.append(("li", joined([say("Abweichung: {what}", what=say(ds.DEVIATIONS[d.kind])), at, d.reason])))
    return out


def _answer_line(check: dict[str, Any], row: Any, good: Optional[bool], who: str, tools: dict[int, int]) -> str:
    """Ein Prüfpunkt im Protokoll: Frage, Wert mit Einheit, Soll, Urteil, womit gemessen, wer."""
    unit = f" {check['unit']}" if check.get("form") == "number" and check.get("unit") else ""
    yes, no = say("Ja"), say("Nein")
    values = ", ".join(yes if v is True else no if v is False else f"{v}{unit}" for v in (row.values or [])) \
        if row is not None else ""
    soll = dc.soll_text(check)
    if soll and check.get("form") == "yesno":
        soll = yes if check["expect"] else no
    tool = tools.get(row.tool_piece_id) if row is not None else None
    return joined([f"{check.get('ask') or ''}: {values or say('Foto')}", say("Soll {value}", value=soll) if soll else None,
                   None if good is None else say("gut") if good else say("nicht gut"),
                   say("gemessen mit {nr}", nr=objects.obj_nr(tool)) if tool else None, who])


def tested_on(got: Any, piece_id: int) -> date:
    """Der Prüftag eines Stücks: der letzte erledigte Schritt mit Prüfpunkten, sonst der letzte überhaupt."""
    facts = {f.id: f for f in got.facts}
    done = [(bool(dc.of_step(got.steps.get(n))), facts[f].created_at) for (p, n), f in got.prog.done.items()
            if p == piece_id and f in facts]
    return clock.local_day(max(done)[1]) if done else clock.today()


def protocols_that_count(db: Session, orders: Iterable[int]) -> dict[tuple[int, int], Paper]:
    """►►► **Welches Prüfprotokoll gilt – EINE Lesart** (Auftrag nach Nummer, ``pieces.id``) ◄◄◄ – das jüngste des Stücks
    in diesem Auftrag, solange danach kein Schritt und keine Antwort des Stücks dazukam, auch kein «Schritt dazu, nur hier», bevor es
    abgeschlossen war (R86), und es dort nicht gesperrt abgeschlossen ist. Gilt es nicht, zählen weder sein Datum noch seine Ablösung (``deadlines``) noch das Tor T6. Der
    Auftrag kommt aus dem Pflichtfeld, gilt also auch für ein Papier über mehrere Stücke. In einem Griff für viele."""
    from ..domain import finish as dfin
    from . import finish
    ids = {nr: i for nr, i in db.query(Order.object_id, Order.id).filter(Order.object_id.in_(set(orders)))}
    if not ids:
        return {}
    newest: dict[tuple[int, int], Paper] = {}
    for nr, found in _papers(db, ids, PROTOCOL_FIELD).items():
        newest |= {(nr, p): paper for paper in found for p in paper.pieces}
    if not newest:
        return {}
    facts = db.query(StepFact.order_id, StepFact.piece_id, func.max(StepFact.created_at)).filter(
        StepFact.order_id.in_(ids.values()), StepFact.piece_id.isnot(None)).group_by(StepFact.order_id, StepFact.piece_id)
    answers = (db.query(StepFact.order_id, StepFact.piece_id, func.max(CheckAnswer.created_at))
               .join(CheckAnswer, CheckAnswer.fact_id == StepFact.id)
               .filter(StepFact.order_id.in_(ids.values()), StepFact.piece_id.isnot(None))
               .group_by(StepFact.order_id, StepFact.piece_id))
    changed: dict[tuple[int, int], Any] = {}
    for o, p, at in [*facts, *answers]:
        changed[o, p] = max(at, changed.get((o, p), at))
    rows = finish._rows(db, list(ids.values()))
    ends = {o: dfin.live(finish._as_rows(found)) for o, found in rows.items()}
    shut = {r.id: r.created_at for found in rows.values() for r in found}
    added: dict[int, list[Any]] = {}
    for o, at in db.query(OrderDeviation.order_id, OrderDeviation.created_at).filter(
            OrderDeviation.order_id.in_(ids.values()), OrderDeviation.kind == "added"):
        added.setdefault(o, []).append(at)

    def counts(nr: int, p: int, paper: Paper) -> bool:
        end, at = ends[ids[nr]].get(p), changed.get((ids[nr], p))
        since = paper.doc.created_at
        if any(since < a and (end is None or a < shut[end.id]) for a in added.get(ids[nr], [])):
            return False
        return (at is None or at <= since) and (end is None or end.outcome != "blocked")

    return {(nr, p): paper for (nr, p), paper in newest.items() if counts(nr, p, paper)}


def counting(db: Session, order: Order) -> dict[tuple[int, int], Paper]:
    """``protocols_that_count`` für einen Auftrag – im Lesedurchgang einmal."""
    return reading.cached(("protocols", order.object_id), lambda: protocols_that_count(db, [order.object_id]))


def standing(db: Session, numbers: Iterable[int]) -> dict[int, set[int]]:
    """Je Prüfprotokoll aus ``numbers`` (Dokumente) die Stücke (Nummern), für die es gilt; andere Dokumente fehlen."""
    rows = db.query(Document.object_id, DocumentRef.object_id).join(DocumentRef, DocumentRef.document_id == Document.id).filter(
        Document.object_id.in_(set(numbers)), DocumentRef.field == PROTOCOL_FIELD, DocumentRef.is_active.is_(True)).all()
    if not rows:
        return {}
    good = protocols_that_count(db, {order for _, order in rows})
    nr = dict(db.query(Piece.id, Piece.object_id).filter(Piece.id.in_({p for _, p in good})).all()) if good else {}
    out: dict[int, set[int]] = {doc: set() for doc, _ in rows}
    for (_, p), paper in good.items():
        out.setdefault(paper.doc.object_id, set()).add(nr[p])
    return out


def is_protocol(doc: Document) -> bool:
    """Ein Prüfprotokoll, das das ERP erstellte (kein hochgeladenes)."""
    return doc.art == PROTOCOL_ART and "piece_ids" in (doc.facts or {})


def _protocol_rows(db: Session, order: Order, got: Any, rows: list[dict[str, Any]]) -> list[tuple[Piece, Optional[date]]]:
    """Die verlangten Zeilen, jede geprüft – die Abweisung steht an ihrer Zeile."""
    if not rows:
        raise Invalid("Für welches Stück? Mindestens eines nennen.", field="rows")
    through = {p.object_id: p for p in _through(db, order, got)}
    out: dict[int, tuple[Piece, Optional[date]]] = {}
    for i, row in enumerate(rows):
        word, found, until = objects.obj_nr(row["piece"]), through.get(row["piece"]), row.get("valid_until")
        if found is None:
            raise Invalid(f"Das Stück {word} ist in diesem Auftrag nicht durch jeden Schritt, oder es ist gesperrt. Das "
                          "Prüfprotokoll folgt danach.", field=f"rows.{i}.piece")
        if found.id in out:
            raise Invalid(f"Das Stück {word} steht zweimal da.", field=f"rows.{i}.piece")
        day = tested_on(got, found.id)
        if until is not None and until < day:
            raise Invalid(f"«Gültig bis» liegt vor dem Prüftag des Stücks {word} ({clock.day(day)}).",
                          field=f"rows.{i}.valid_until")
        out[found.id] = (found, until)
    return list(out.values())


def make_protocol(db: Session, actor: UserProfile, order: Order, rows: list[dict[str, Any]]) -> list[Document]:
    """►► **«Prüfprotokoll erstellen»** – je Zeile (``piece``, ``valid_until`` oder leer) ein eigenes Papier, am Auftrag und
    am Stück; ganz oder gar nicht. ◄◄ Mit Datum löst es die Fristen ab, die es erledigt (``deadlines.supersede``); leer
    gilt die bisherige Frist weiter."""
    from . import deadlines, steps
    locks.xact(db, locks.STEP, order.object_id)
    got = steps.load(db, order)
    wanted = _protocol_rows(db, order, got, rows)
    had = [i for (facts,) in db.query(Document.facts).join(DocumentRef, DocumentRef.document_id == Document.id).filter(
        DocumentRef.object_id == order.object_id, DocumentRef.field == PROTOCOL_FIELD)
        for i in (facts or {}).get("piece_ids", [])]
    out = []
    for found, until in wanted:
        n, times = _count(db, order.object_id, PROTOCOL_FIELD) + 1, had.count(found.id) + 1
        doc = _file(db, actor, html=_protocol_html(db, order, got, found, until, times), art=PROTOCOL_ART,
                    name=f"{_name(order, 1)}, Stück {objects.obj_nr(found.object_id)}{_again(times)}", at=order.object_id,
                    field=PROTOCOL_FIELD, n=n,
                    facts={"piece_ids": [found.id], "valid_until": until.isoformat() if until else None})
        doc.valid_until = until
        documents.add_refs(db, doc, [documents.RefIn(object_id=found.object_id)])
        if until is not None:
            deadlines.supersede(db, order, found, doc)
        out.append(doc)
    return out


def _protocol_html(db: Session, order: Order, got: Any, found: Piece, until: Optional[date], times: int) -> str:
    from . import a4, legal
    with tongue.speaking(language_for(db, order)):
        w = a4.Writing(word=say("Prüfprotokoll"), title=say("Auftrag {nr}", nr=objects.obj_nr(order.object_id)) + _again(times),
                       day=clock.day(clock.today()), intro=[f"{say('Gültig bis')}: {clock.day(until)}"] if until else [],
                       sections=[legal.Section(title=say("Stück {nr}", nr=objects.obj_nr(found.object_id)),
                                               blocks=_protocol_blocks(db, got, found))])
        return a4.written(w, sender=_sender(_firm(db, order)), signers=[])


# ─── Konformitätserklärung ──────────────────────────────────────────────────────────────────────────

def needs_conformity(got: Any, found: Piece) -> bool:
    """►► **Verlangt der Schluss eine KE für dieses Stück?** – die Vorlage wählt sie, oder ein Prüfpunkt Ja/Nein mit
    ``paper_if`` wurde so beantwortet (R48). ◄◄"""
    content = dict(got.version.content or {}) if got.version is not None else {}
    if "conformity" in tpl.finish_papers(content):
        return True
    for n, step in got.steps.items():
        fact = got.prog.done.get((found.id, n))
        for j, check in enumerate(dc.of_step(step)):
            want = check.get("paper_if")
            live = got.prog.answers.get((fact, j)) if fact else None
            row = next((a for a in got.answers if live is not None and a.id == live.id), None)
            if isinstance(want, bool) and row is not None and want in (row.values or []):
                return True
    return False


def conformity_wanted(db: Session, got: Any, found: Piece) -> bool:
    """Gehört zu diesem Stück eine Erklärung? Die Vorlage oder ein Prüfpunkt verlangt sie, oder das Stück ist so eingeordnet."""
    mappe = conformity.folder(db, found)
    return (needs_conformity(got, found) or "case" in mappe.entries) and mappe.paper.kind != "none"


def signer_of(db: Session, firm: Optional[CompanySettings]) -> Optional[UserProfile]:
    """Wer die KE unterschreibt – die hinterlegte Person, sonst der Admin (der älteste)."""
    oid = firm.conformity_signer_object_id if firm is not None else None
    if oid:
        return people.by_object_id(db, oid)
    return db.query(UserProfile).filter(UserProfile.role == policy.ADMIN_ROLE).order_by(UserProfile.id).first()


def set_signer(db: Session, actor: UserProfile, company: int, person: Optional[int],
               function: Optional[str] = None) -> CompanySettings:
    """►► **Wer Konformitätserklärungen unterschreibt** (S4), mit Funktion – nur der Admin; leer heisst: der Admin. ◄◄"""
    policy.require(actor, "company.own")
    firm = sites.require_own(db, company)
    who = None
    if person is not None:
        who = people.by_object_id(db, person)
        if who is None or not policy.is_staff(who):
            raise Invalid(f"«{objects.obj_nr(person)}» ist keine Person des Personals.", field="person")
    firm.conformity_signer_object_id = who.object_id if who else None
    firm.conformity_signer_function = " ".join((function or "").split()) or None
    db.flush()
    return firm


@dataclass(frozen=True)
class Conformity:
    """Der Stand der KE eines Stücks: ``none`` · ``waiting`` · ``signed`` · ``declined`` · ``outdated`` (die Mappe hat sich
    danach geändert)."""

    state: str
    number: Optional[int] = None
    signer: Optional[str] = None


def conformity_of(db: Session, found: Piece) -> Conformity:
    """Die jüngste KE am Stück – gilt nur mit der Unterschrift ihres Blocks auf genau diesem Papier."""
    papers = papers_of(db, found.object_id, CONFORMITY_FIELD)
    if not papers:
        return Conformity("none")
    doc = papers[-1].doc
    state, name = _state(doc, documents.signatures_of(db, [doc.id])[doc.id])
    if state == "waiting" and not policy.is_staff(people.by_object_id(db, (doc.facts or {}).get("signer") or 0)):
        return Conformity("none")            # wer unterschreiben sollte, arbeitet nicht mehr hier: neu erstellen
    if (doc.facts or {}).get("folder") != conformity.folder(db, found).stamp:
        return Conformity("outdated", doc.object_id, name)
    return Conformity(state, doc.object_id, name)


def _state(doc: Document, sigs: list[Any]) -> tuple[str, Optional[str]]:
    """``waiting`` · ``signed`` · ``declined`` und wer – aus dem Block der Person auf genau diesem Papier."""
    signer = (doc.facts or {}).get("signer")
    sig = next((s for s in sigs if s.person_object_id == signer), None)
    name = sig.name if sig is not None else (doc.facts or {}).get("signer_name")
    if sig is not None and sig.declined_at is not None:
        return "declined", name
    if sig is not None and sig.signed_at is not None and sig.sha256 == doc.sha256:
        return "signed", name
    return "waiting", name


def _protocol_missing(db: Session, order: Order, got: Any, found: Piece) -> bool:
    """Verlangt die Vorlage ein Prüfprotokoll, und für dieses Stück gilt keines?"""
    content = dict(got.version.content or {}) if got.version is not None else {}
    return "protocol" in tpl.finish_papers(content) and (order.object_id, found.id) not in counting(db, order)


def conformity_problem(db: Session, order: Order, got: Any, found: Piece) -> Optional[str]:
    """►► **Warum für dieses Stück (noch) keine KE erstellt wird** – ``None``: es geht. ◄◄"""
    from . import finish
    word = objects.obj_nr(found.object_id)
    if _article(db, found)[1].get("maturity") == "sample":
        return f"Das Stück {word} ist ein Muster – ein Muster bekommt keine Konformitätserklärung (R27)."
    mappe = conformity.folder(db, found)
    if mappe.paper.kind not in ("own", "open"):
        return mappe.paper.sentence
    if mappe.paper.kind == "own" and clock.today() < dk.LAW_FROM:
        return (f"Das neue Recht gilt ab dem {clock.day(dk.LAW_FROM)}, erst dann entsteht die Konformitätserklärung. Wird das Stück vorher "
                "geliefert: in der Mappe zur Konformität bei der Einordnung sagen.")
    if mappe.missing:
        rest = len(mappe.missing) - 1
        return (f"In der Mappe zur Konformität des Stücks {word} fehlt noch etwas. {mappe.missing[0]}"
                + (f" Dazu {rest} weitere{'r Punkt' if rest == 1 else ' Punkte'}." if rest else ""))
    if found.id not in got.prog.units:
        return f"Das Stück {word} gehört nicht zu diesem Auftrag."
    if finish.is_blocked(got, pieces.seen(db, found)) or found.id not in {p.id for p in _through(db, order, got)}:
        return f"Das Stück {word} ist nicht durch jeden Schritt – die Konformitätserklärung folgt danach."
    if _protocol_missing(db, order, got, found):
        return (f"Zuerst das Prüfprotokoll des Stücks {word} – auf ihm beruht die Konformitätserklärung.")
    if conformity_of(db, found).state in ("waiting", "signed"):
        return f"Für das Stück {word} gibt es die Konformitätserklärung schon."
    firm = _firm(db, order)
    if signer_of(db, firm) is None:
        return "Niemand ist hinterlegt, der die Konformitätserklärung unterschreibt."
    if firm is None or not firm.conformity_signer_function:
        return ("Die Funktion der Person fehlt, die unterschreibt. Der Admin trägt sie an der Gesellschaft ein, z. B. "
                "«Geschäftsführung».")
    return None


def make_conformity(db: Session, actor: UserProfile, order: Order, piece_nr: int, lang: str = tongue.SOURCE) -> Document:
    """►► **«Konformitätserklärung erstellen»** – am Stück, in der gewählten Sprache, mit einem Block für die bevollmächtigte
    Person. ◄◄"""
    from . import a4, steps
    locks.xact(db, locks.STEP, order.object_id)
    found = db.query(Piece).filter(Piece.object_id == piece_nr).one_or_none()
    if found is None:
        raise NotFound(f"Ein Stück {objects.obj_nr(piece_nr)} gibt es nicht.", field="piece")
    got = steps.load(db, order)
    why = conformity_problem(db, order, got, found)
    if why:
        raise Invalid(why, field="piece")
    firm = _firm(db, order)
    signer = signer_of(db, firm)
    mappe = conformity.folder(db, found)
    n = _count(db, found.object_id, CONFORMITY_FIELD) + 1
    nr = f"{objects.obj_nr(found.object_id)}" + (f"/{n}" if n > 1 else "")
    data = mappe.value("data") or {}
    with tongue.speaking(lang):
        w = a4.Writing(word=say("EU-Konformitätserklärung") if data.get("eu") else say("Konformitätserklärung"),
                       title=f"{say('Nr.')} {nr}", day=clock.day(clock.today()), sections=_declaration(db, found, firm, mappe))
        html = a4.written(w, sender=_sender(firm), signers=[a4.Sign(
            object_id=signer.object_id, name=signer.display_name or signer.email or "", party=say("Für den Hersteller"),
            firm=sites.legal_name(firm), function=firm.conformity_signer_function or "")])
    return _file(db, actor, html=html, art=CONFORMITY_ART, name=f"{data['product']}, Stück {nr}", at=found.object_id,
                 field=CONFORMITY_FIELD, n=n,
                 facts={"piece_ids": [found.id], "order": order.object_id, "signer": signer.object_id,
                        "signer_name": signer.display_name, "folder": mappe.stamp})


def _machine(db: Session, found: Piece, data: dict[str, Any], case: dict[str, Any]) -> list[tuple[str, str]]:
    """Nummer 1: die Maschine – Produkt, Typ, Seriennummer, Baujahr, Tragfähigkeit, und ob sie wesentlich verändert ist."""
    out = [say("Produkt: {value}", value=data["product"]), say("Typ: {value}", value=_article(db, found)[0]),
           say("Seriennummer: {value}", value=objects.obj_nr(found.object_id)), say("Baujahr: {value}", value=data["year"])]
    if data.get("lifts"):
        out.append(say("Tragfähigkeit: {value} kg", value=dk.plain(dk.Decimal(data["capacity_kg"]))))
    if case.get("kind") == "change":
        out.append(say("Wesentlich veränderte Maschine: {value}", value=case["reason"]))
    return [("li", x) for x in out]


def _law(data: dict[str, Any]) -> list[tuple[str, str]]:
    """Nummer 6: das Recht, das sie erfüllt – der Union (nur, wenn sie dorthin geht) und der Schweiz."""
    union, swiss = dk.acts_of(data)
    head = ([("p", say("Der unter Nummer 5 genannte Gegenstand der Erklärung erfüllt die folgenden Harmonisierungsrechtsvorschriften "
                       "der Union:")), *(("li", x) for x in union),
             ("p", say("Ebenso erfüllt er die folgenden Vorschriften der Schweiz:"))] if union else
            [("p", say("Der unter Nummer 5 genannte Gegenstand der Erklärung erfüllt die folgenden Vorschriften:"))])
    return [*head, *(("li", x) for x in swiss),
            ("p", say("Die Erfüllung der anwendbaren grundlegenden Sicherheits- und Gesundheitsschutzanforderungen nach Anhang III der "
                      "Verordnung (EU) 2023/1230 wurde nachgewiesen."))]


def _declaration(db: Session, found: Piece, firm: CompanySettings, mappe: "conformity.Folder") -> list[Any]:
    """►►► **Der Text der Erklärung** ◄◄◄ – Verordnung (EU) 2023/1230, Anhang V Teil A, Nummer für Nummer; die Pflichtsätze
    wörtlich (in Schweizer Schreibweise), in jeder Sprache nach deren amtlicher Fassung. Werte nur aus der Mappe, nie frei
    geschrieben."""
    from . import legal
    data, case = mappe.value("data") or {}, mappe.value("case") or {}
    seat = legal.values_of(firm)
    place = " ".join(x for x in (seat.get("plz"), seat.get("ort")) if x)
    norms = [("li", x) for x in data.get("norms") or []] or [
        ("p", say("Keine. Wie die Anforderungen erfüllt sind, steht in den technischen Unterlagen."))]
    rows: list[tuple[str, list[tuple[str, str]]]] = [
        (say("Maschine"), _machine(db, found, data, case)),
        (say("Hersteller"), [("p", ", ".join(x for x in (seat.get("firma"), seat.get("strasse"), place) if x))]),
        (say("Ort des Einbaus"), [("p", data.get("site") or say("Nicht fest in ein Gebäude eingebaut."))]),
        (say("Verantwortung"), [("p", say("Die alleinige Verantwortung für die Ausstellung dieser Konformitätserklärung trägt der "
                                          "Hersteller."))]),
        (say("Gegenstand der Erklärung"), [("p", say("{product}, Seriennummer {nr}. {description}", product=data["product"],
                                                     nr=objects.obj_nr(found.object_id), description=data["description"]))]),
        (say("Vorschriften"), _law(data)),
        (say("Angewandte Normen und andere technische Spezifikationen"), norms),
        (say("Notifizierte Stelle"), [("p", say("Keine beteiligt."))]),
        (say("Verfahren"), [("p", say("Die Maschine oder das dazugehörige Produkt unterliegt dem Konformitätsbewertungsverfahren auf "
                                      "der Grundlage einer internen Fertigungskontrolle (Modul A)."))]),
        (say("Unterschrift"), [("p", say("Unterzeichnet für und im Namen von: {firm}.", firm=seat.get("firma"))),
                               ("p", say("Ort und Datum der Ausstellung: {place}, {day}.", place=seat.get("ort"),
                                         day=clock.day(clock.today())))])]
    return [legal.Section(title=f"{i}. {title}", blocks=blocks) for i, (title, blocks) in enumerate(rows, start=1)]


# ─── Was T6 beim Kunden verlangt ────────────────────────────────────────────────────────────────────

def papers_problem(db: Session, order: Order, got: Any, found: Piece) -> Optional[str]:
    """►► **Fehlt ein Papier, bevor dieses Stück zum Kunden geht?** (R48, S6) – das Prüfprotokoll, wenn die Vorlage
    es wählt; die unterschriebene KE, wenn die Vorlage oder ein Prüfpunkt sie verlangt. ◄◄"""
    word = objects.obj_nr(found.object_id)
    if _protocol_missing(db, order, got, found):
        return f"Das Prüfprotokoll des Stücks {word} fehlt, oder es wurde danach etwas geändert – «Prüfprotokoll erstellen»."
    mappe = conformity.folder(db, found)
    if conformity_wanted(db, got, found):
        if mappe.paper.kind in ("maker", "outside"):          # das Papier kommt von aussen: es liegt in der Mappe, oder nicht
            return f"Mappe zur Konformität des Stücks {word}: {mappe.missing[0]}" if mappe.missing else None
        ke = conformity_of(db, found)
        if ke.state in ("none", "declined", "outdated"):
            return (conformity_problem(db, order, got, found)
                    or f"Die Konformitätserklärung des Stücks {word} fehlt – «Konformitätserklärung erstellen».")
        if ke.state == "waiting":
            return (f"Die Konformitätserklärung {objects.obj_nr(ke.number)} wartet auf die Unterschrift von "
                    f"{ke.signer or 'der bevollmächtigten Person'}.")
    return None


# ─── Die Aufgabe «unterschreiben» ───────────────────────────────────────────────────────────────────

def _tasks(db: Session, staff: list[UserProfile]) -> list[Any]:
    """►► **Aufgabe «Konformitätserklärung unterschreiben»** (N5) – ``conformity:<Dokument>`` am Papier, nur für die
    Person ihres Blocks, solange die jüngste Erklärung eines Stücks auf sie wartet. ◄◄ Arbeitet sie nicht mehr hier,
    gilt das Papier nicht (``conformity_of``) und das Lager erstellt es neu."""
    from . import tasks
    rows = (db.query(DocumentRef.object_id, Document).join(Document, DocumentRef.document_id == Document.id)
            .filter(DocumentRef.field == CONFORMITY_FIELD, DocumentRef.is_active.is_(True),
                    Document.deleted_at.is_(None)).order_by(DocumentRef.id).all())
    latest = {piece: doc for piece, doc in rows}              # je Stück gilt die jüngste
    ids = [d.id for d in latest.values()]
    signed, hangs = documents.signatures_of(db, ids), documents.hanging_at(db, ids)
    here = {p.object_id for p in staff}
    out = []
    for doc in latest.values():
        if _state(doc, signed[doc.id])[0] != "waiting" or hangs.get(doc.id):
            continue
        signer = (doc.facts or {}).get("signer")
        if signer in here:
            out.append(tasks.Task(key=f"conformity:{doc.object_id}", object_id=doc.object_id, part=SIGN_PART,
                                  competence=None, since=doc.created_at, only=signer))
    return out


# ─── Von Hand legt diese Papiere niemand ab ─────────────────────────────────────────────────────────

def _refuse(word: str):
    def handler(db: Session, actor: UserProfile, doc: Document, object_id: int, part: Optional[str],
                extra: dict[str, Any]) -> Optional[str]:
        raise Invalid(f"{word} erstellt das ERP am Auftrag («{word} erstellen»).", field="field")
    return handler


def _frozen(db: Session, doc: Document) -> Optional[str]:
    """Ein Prüfprotokoll des ERP bleibt (das nächste gilt statt seiner); eine unterschriebene Konformitätserklärung bleibt
    zehn Jahre (Verordnung (EU) 2023/1230, Art. 10 Abs. 3)."""
    if is_protocol(doc):
        return "Ein Prüfprotokoll bleibt, wie es ist. Stimmt etwas nicht: am Auftrag ein neues Protokoll erstellen."
    if doc.art != CONFORMITY_ART or "folder" not in (doc.facts or {}):
        return None
    state = _state(doc, documents.signatures_of(db, [doc.id])[doc.id])[0]
    if state == "signed":
        return "Eine unterschriebene Konformitätserklärung bleibt, wie sie ist (Aufbewahrung zehn Jahre)."
    if state == "waiting" and _spent(db, doc) is None:
        return "Diese Konformitätserklärung wird im ERP unterschrieben, nicht mit einem Scan ersetzt."
    return None


def _spent(db: Session, doc: Document) -> Optional[str]:
    """Die Erklärung gilt nicht mehr: ihre Mappe hat sich geändert. Das Etikett am Papier, und niemand unterschreibt sie noch."""
    facts = doc.facts or {}
    if doc.art != CONFORMITY_ART or "folder" not in facts:
        return None
    found = db.get(Piece, (facts.get("piece_ids") or [0])[0])
    return "Gilt nicht mehr, die Mappe wurde geändert" if found and conformity.folder(db, found).stamp != facts["folder"] else None


documents.FROZEN.append(_frozen)
documents.SPENT.append(_spent)
documents.STAMPS.append(_spent)


def _register() -> None:
    from . import fields
    from . import tasks
    tasks.source(lambda db, staff, now: _tasks(db, staff))
    fields.handler(DELIVERY_FIELD, _refuse(DELIVERY_ART))
    fields.handler(PROTOCOL_FIELD, _refuse(PROTOCOL_ART))
    fields.handler(CONFORMITY_FIELD, _refuse(CONFORMITY_ART))


_register()
