"""►►► **«Ware fehlt» – bevor es zu spät ist** (Neubau E15; R74, Entscheid des Inhabers 22.12.2026). ◄◄◄

Was die Wiederholungen in den nächsten Monaten brauchen, wird der Reihe nach vom Vorhandenen abgezogen: Bestand «frei bei
uns», dazu was bestellt ist oder gerade entsteht, minus was laufende Aufträge noch brauchen. Der erste Termin, für den
es nicht reicht, wird **eine** Aufgabe des Büros am Artikel (``article-supply:<Artikel>``) – ab dem Tag, an dem man
bestellen bzw. produzieren muss (gelernte Lieferzeit bzw. gelernter Lauf, ``leadtime``). Ohne Erfahrung sofort, aber nur
für den nächsten Termin einer Kette. «Bestellt» lässt sie ruhen, bis die Ware da sein müsste.

Nichts wird gespeichert; gerechnet wird bei jeder Frage neu.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..domain import competences
from ..domain import loop as dl
from ..domain import money as dm
from ..domain import piece as dp
from ..domain import template as tpl
from ..domain.errors import Invalid, NotFound
from ..models import Order, OrderDeviation, OrderPiece, Piece, Version
from . import articles, finish, leadtime, log, objects, pieces, planning, steps, tasks, uses

ZERO = Decimal(0)
KEY = "article-supply:{article}"


@dataclass(frozen=True)
class Want:
    """Ein Termin einer Kette und was er braucht."""

    root: Order
    on: date
    start: date                     # wann der Auftrag entstehen soll
    next: bool                      # der nächste Termin seiner Kette
    needs: dict[int, Decimal]


@dataclass(frozen=True)
class Miss:
    """Was fehlt: der erste Termin, für den es nicht reicht."""

    article: int
    short: Decimal
    root: Order
    on: date
    made: bool                      # wir machen ihn selbst (sonst bestellen)
    lead: Optional[int]             # Lieferzeit in Tagen bzw. Lauf in Arbeitstagen; None: keine Erfahrung
    since: Optional[date]           # ab wann bestellen/produzieren; None: noch nicht zu sagen
    late: Optional[date] = None     # eine Bestellung, die da sein müsste


@dataclass
class Outlook:
    """Der Blick voraus: je Artikel, was fehlt – und je Termin, was heute noch nicht da ist."""

    miss: dict[int, Miss] = field(default_factory=dict)
    lacking: dict[tuple[int, date], dict[int, Decimal]] = field(default_factory=dict)


# ─── Der Bedarf ─────────────────────────────────────────────────────────────────────────────────────

def _material(db: Session, content: dict[str, Any], units: int) -> dict[int, Decimal]:
    """Was ein Auftrag nach dieser Fassung verbraucht (Betriebsmittel nie)."""
    out: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for step in tpl.steps(content):
        for use in step.get("uses") or []:
            if use.get("quantity") is not None:
                out[use["article"]] += Decimal(str(use["quantity"])) * units
    return dict(out)


def of_chain(db: Session, root: Order, version: Version) -> dict[int, Decimal]:
    """►► **Was jeder Termin dieser Kette braucht** – das «Womit» ihrer Schritte, dazu, was die Wurzel selbst aus dem
    Bestand lieferte (vorhandene Stücke von uns, keine Betriebsmittel; bleibt das Stück bei uns, fehlt nichts). ◄◄"""
    content = dict(version.content or {})
    held = finish.worked_on(db, root)
    made = [p for p in held if p.origin == dp.MADE]
    out: dict[int, Decimal] = defaultdict(lambda: ZERO)
    how = tpl.start_pieces(content)
    units = len(made) if how == "new" else len(held) if how == "existing" else 1
    for article, q in _material(db, content, max(1, units)).items():
        out[article] += q
    if how == "existing" and tpl.fallback_good(content, False) == "customer":
        for article, q in _delivered(db, held).items():
            out[article] += q
    return dict(out)


def _delivered(db: Session, held: list[Piece]) -> dict[int, Decimal]:
    seen, out = pieces.facts_of(db, held), defaultdict(lambda: ZERO)
    for p in held:
        if not seen[p.id].facts.asset and p.origin != "customer":
            out[p.article_object_id] += p.content
    return out


def _running(db: Session, wanted: set[int], waiting: dict[int, dict[int, Decimal]]) -> dict[int, Decimal]:
    """►► **Was laufende Aufträge noch brauchen** – je offenem Schritt und Stück sein «Womit», minus was sie davon
    schon gegriffen haben. ``waiting``: Aufträge aus einer Kette (``orders.id``), deren Stücke noch niemand gegriffen
    hat, mit dem Bedarf ihrer Kette. ◄◄"""
    using = [v.id for v in db.query(Version) if any(
        u.get("article") in wanted for s in tpl.steps(dict(v.content or {})) for u in s.get("uses") or [])]
    added = {d.order_id for d in db.query(OrderDeviation).filter(OrderDeviation.kind == "added")
             if any(u.get("article") in wanted for u in (d.content or {}).get("uses") or [])}
    rows = db.query(Order).filter(Order.loop_to.is_(None),
                                  Order.version_id.in_(using) | Order.id.in_({*waiting, *added})).all()
    out: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for o in rows:
        if planning.closed(db, o):
            continue
        need = dict(waiting.get(o.id) or {}) if not pieces.of_order(db, o) else {}
        if not need:
            need = _open(steps.load(db, o))
            for s in pieces.facts_of(db, pieces.of_order(db, o)).values():
                a = s.piece.article_object_id
                if a in need and s.piece.origin != dp.MADE and s.order is not None:
                    need[a] = max(ZERO, need[a] - s.rest)
        for a, q in need.items():
            if a in wanted:
                out[a] += q
    return out


def _open(got: steps.Loaded) -> dict[int, Decimal]:
    out: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for n, step in got.steps.items():
        for use in step.get("uses") or []:
            if use.get("quantity") is None or n in got.prog.skipped:
                continue
            left = len(got.prog.needs(n))
            out[use["article"]] += Decimal(str(use["quantity"])) * left
    return dict(out)


def _making(db: Session, wanted: set[int]) -> dict[int, Decimal]:
    """Was gerade entsteht: neue Stücke in laufenden Aufträgen."""
    rows = (db.query(Piece).join(OrderPiece, OrderPiece.piece_id == Piece.id)
            .filter(Piece.article_object_id.in_(wanted), Piece.origin == dp.MADE).distinct().all()) if wanted else []
    out: dict[int, Decimal] = defaultdict(lambda: ZERO)
    for s in pieces.facts_of(db, rows).values():
        if s.state == "in_order":
            out[s.piece.article_object_id] += s.rest
    return out


# ─── Der Blick voraus ───────────────────────────────────────────────────────────────────────────────

def _made(db: Session, article: int) -> bool:
    """Machen wir ihn selbst? Es entscheidet das jüngste Stück – ohne eines wird er beschafft."""
    last = (db.query(Piece.origin).filter(Piece.article_object_id == article, Piece.origin.in_([dp.MADE, "supplier"]))
            .order_by(Piece.id.desc()).first())
    return last is not None and last[0] == dp.MADE


def outlook(db: Session, wants: Iterable[Want], waiting: dict[int, dict[int, Decimal]]) -> Outlook:
    """►►► **Wofür es reicht und wofür nicht** – alle Termine der Reihe nach vom Vorhandenen abgezogen. ◄◄◄"""
    rows = sorted(wants, key=lambda w: (w.on, w.root.id))
    wanted = {a for w in rows for a in w.needs}
    if not wanted:
        return Outlook()
    have, busy, making = pieces.stock(db, wanted), _running(db, wanted, waiting), _making(db, wanted)
    now = {a: have.get(a, ZERO) - busy.get(a, ZERO) for a in wanted}
    soon = {a: now[a] + making.get(a, ZERO) + leadtime.coming(db, a).due for a in wanted}
    out = Outlook()
    for w in rows:
        for a, q in w.needs.items():
            now[a] -= q
            soon[a] -= q
            if now[a] < 0:
                out.lacking.setdefault((w.root.id, w.on), {})[a] = min(q, -now[a])
            if soon[a] < 0 and a not in out.miss:
                out.miss[a] = _miss(db, w, a, -soon[a])
    return out


def _miss(db: Session, w: Want, article: int, short: Decimal) -> Miss:
    """Ab wann man handeln muss – mit Erfahrung rechtzeitig, ohne sofort, aber nur für den nächsten Termin."""
    made = _made(db, article)
    late = leadtime.coming(db, article).late
    if made:
        lead = dl.usual(leadtime.runs(db, article=article))
        cal = leadtime.calendar(db, w.root.company_object_id)
        since = dl.before(w.start, lead, cal.works, date.min + timedelta(days=1)) if lead is not None else None
    else:
        lead = dl.usual(leadtime.delivery(db, article)[0])
        since = w.start - timedelta(days=lead) if lead is not None else None
    if since is None and w.next:
        since = clock.today()
    return Miss(article, short, w.root, w.on, made, lead, since, late)


# ─── Sätze, Aufgaben, «Bestellt» ────────────────────────────────────────────────────────────────────

def sentence(m: Miss, unit: str) -> str:
    """►► **Der Satz** – wie viel, wofür, bis wann, und woher die Zahl kommt. ◄◄"""
    head = f"{dm.qty_text(m.short)} {unit} {'fehlt' if m.short == 1 else 'fehlen'} für den {clock.day(m.on)}."
    if m.late is not None:
        return f"{head} Bestellt ist er – die Ware müsste seit dem {clock.day(m.late)} da sein."
    do = "produzieren" if m.made else "bestellen"
    if m.since is None:
        return f"{head} Das eilt noch nicht – vorher kommt ein anderer Termin."
    if m.lead is None:
        return f"{head} Noch keine Erfahrung, wie lange es dauert – darum am besten jetzt {do}."
    took = (f"Ihn zu machen dauert üblicherweise {_days(m.lead, 'Arbeitstag')}" if m.made
            else f"Die Lieferzeit ist üblicherweise {_days(m.lead, 'Tag')}")
    return f"{head} {took} – {do} bis {clock.day(m.since)}."


def _days(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}e"


def ordered(db: Session, article_nr: int, quantity: Any) -> None:
    """►► **«Bestellt»** – die Menge ist unterwegs: die Meldung ruht, bis sie da sein müsste, und die Lieferzeit lernt
    vom Eingang, der sie voll macht. ◄◄"""
    from ..domain import number
    found = articles.get(db, article_nr)
    try:
        amount = number.decimal(quantity)
    except ValueError as exc:
        raise Invalid(str(exc), field="quantity") from None
    if amount is None or amount <= 0 or amount >= Decimal("1e9") or amount != amount.quantize(Decimal("0.001")):
        raise Invalid("Die bestellte Menge ist eine Zahl über 0 mit höchstens drei Nachkommastellen.", field="quantity")
    log.event(db, leadtime.ORDERED, found.object_id, {"quantity": dm.qty_text(amount)})
    db.flush()


def drop(db: Session, article_nr: int, order: int, reason: Any) -> None:
    """►► **«Kommt nicht mehr»** (oder vertippt) – mit Grund im Verlauf: was von diesem «Bestellt» noch fehlt, ist
    nicht mehr unterwegs und zählt keine spätere Lieferung an. Was schon kam, bleibt. ◄◄"""
    found, why = articles.get(db, article_nr), str(reason or "").strip()
    if not why:
        raise Invalid("Warum kommt der Rest nicht mehr? Bitte ein Grund.", field="reason")
    row = next((o for o in leadtime.delivery(db, found.object_id)[1] if o.id == order), None)
    if row is None:
        raise NotFound(f"Am Artikel {objects.obj_nr(found.object_id)} ist diese Bestellung nicht mehr offen.")
    log.event(db, leadtime.DROPPED, found.object_id, {"ordered": row.id, "quantity": row.quantity, "reason": why})
    db.flush()


def view(db: Session, article_nr: int) -> dict[str, Any]:
    """►► **Was an einem Artikel zu beschaffen ist** – was fehlt, bis wann, was unterwegs ist. ◄◄"""
    from . import loops
    found = articles.get(db, article_nr)
    kind = uses.kinds(db, {article_nr}).get(article_nr)
    unit = kind.unit if kind else ""
    m = loops.outlook(db).miss.get(found.object_id)
    took, open_ = leadtime.delivery(db, found.object_id)
    return {"unit": unit, "lead_days": dl.usual(took),
            "miss": None if m is None else {
                "short": dm.qty_text(m.short), "on": m.on, "since": m.since, "made": m.made, "late": m.late is not None,
                "order": m.root.object_id, "sentence": sentence(m, unit),
                "due": m.since is not None and m.since <= clock.today()},
            "coming": [{"id": o.id, "day": o.day, "quantity": o.quantity, "whole": o.whole, "expected": o.expected,
                        "late": o.expected < clock.today()} for o in open_]}


def _tasks(db: Session) -> list[tasks.Task]:
    """Je Artikel höchstens eine Aufgabe – ab dem Tag, an dem man handeln muss."""
    from . import loops
    today = clock.today()
    return [tasks.Task(key=KEY.format(article=a), object_id=a, part="bestand", competence=competences.BUERO,
                       since=tasks.start_of(m.since))
            for a, m in loops.outlook(db).miss.items() if m.since is not None and m.since <= today]


tasks.source(lambda db, staff, now: _tasks(db))


def names(db: Session, lacking: dict[int, Decimal]) -> list[str]:
    """«Ölfilter 100000123: 2 Stk» – was für einen Termin heute noch nicht da ist."""
    kinds = uses.kinds(db, set(lacking))
    return [f"{(k.name if k else '') or 'Artikel'} {objects.obj_nr(a)}: {dm.qty_text(q)} {k.unit if k else ''}".strip()
            for a, q in sorted(lacking.items()) for k in [kinds.get(a)]]
