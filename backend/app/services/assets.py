"""►►► **Anlagen – EINE Stelle** (Neubau E14; ``domain/assets``). ◄◄◄

Der Wert gehört ans **Stück**, nicht an den Artikel: zwei gleiche Maschinen haben eigene Preise, Daten und Abgänge.
Gespeichert sind nur Tatsachen (``piece_assets``, append-only): die Anschaffung, eine wertvermehrende Investition, der
Abgang. Monatsbetrag, Buchwert und Verzeichnis sind abgeleitet.

**Eingefroren wird mit «abgeschlossen bis»** (``book``, gerufen von ``periods.close``): je Gesellschaft EIN
Geldereignis «Abschreibung» mit dem Betrag je Stück – Soll kumuliert minus schon gebucht. So fällt eine spätere
Berichtigung in die nächste offene Periode, und Geschlossenes bleibt. Das Geldereignis trägt keine Geldzeilen (wie der
Lohnlauf); die Beträge stehen in ``asset_bookings`` und sind im Log geheim.

Sehen und pflegen darf es nur der Admin (``policy`` «costs»).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import clock, locks
from ..domain import assets as da
from ..domain import gates, number, policy
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import AssetBooking, MoneyEvent, Piece, PieceAsset, PieceMark, UserProfile
from . import journal, objects, periods, pieces, record_labels, sites

KIND = "depreciation"


@dataclass
class Asset:
    """Ein Stück im Verzeichnis der Anlagen."""

    piece: Piece
    rows: list[PieceAsset]              # die geltenden Zeilen «in», die älteste zuerst
    out: Optional[PieceAsset]           # der Abgang von Hand
    end: Optional[date]                 # der Tag des Abgangs – auch verschrottet

    @property
    def posts(self) -> list[da.Post]:
        return [da.Post(r.value, r.rate, r.day, r.opening) for r in self.rows]


def _live(rows: list[PieceAsset]) -> list[PieceAsset]:
    gone = {r.replaces_id for r in rows}
    return [r for r in rows if r.id not in gone and r.kind != "void"]


def read(db: Session, held: list[Piece]) -> dict[int, Asset]:
    """►► **Die Anlagen unter diesen Stücken** (``pieces.id``) – drei Abfragen, wie viele es auch sind. ◄◄"""
    by_id = {p.id: p for p in held}
    rows: dict[int, list[PieceAsset]] = defaultdict(list)
    for r in db.query(PieceAsset).filter(PieceAsset.piece_id.in_(by_id)).order_by(PieceAsset.id) if by_id else []:
        rows[r.piece_id].append(r)
    scrapped = {m.piece_id: clock.local_day(m.created_at) for m in db.query(PieceMark).filter(
        PieceMark.piece_id.in_(rows), PieceMark.kind == "scrapped")} if rows else {}
    out: dict[int, Asset] = {}
    for pid, found in rows.items():
        live = _live(found)
        own = sorted((r for r in live if r.kind == "in"), key=lambda r: (r.day, r.id))
        away = next((r for r in live if r.kind == "out"), None)
        out[pid] = Asset(by_id[pid], own, away, away.day if away else scrapped.get(pid))
    return out


def of_company(db: Session, company: int) -> list[Asset]:
    held = (db.query(Piece).filter(Piece.company_object_id == company,
                                   Piece.id.in_(db.query(PieceAsset.piece_id))).order_by(Piece.object_id).all())
    return list(read(db, held).values())


# ─── Eingeben ───────────────────────────────────────────────────────────────────────────────────────

def _amount(raw: Any, field: str) -> Optional[Decimal]:
    try:
        found = number.decimal(raw)
    except ValueError as exc:
        raise Invalid(str(exc), field=field) from exc
    if found is not None and found != found.quantize(da.CENT):
        raise Invalid("Ein Betrag hat höchstens zwei Nachkommastellen.", field=field)
    return found


def problem(db: Session, found: Piece) -> Optional[str]:
    """Warum dieses Stück keine Anlage sein kann – oder ``None``."""
    s = pieces.seen(db, found)
    if not s.facts.asset:
        return "Abgeschrieben wird nur ein Betriebsmittel – Material und Ware sind Bestand."
    if not pieces.ours(db, [found], sale=True)[found.id]:
        return "Das Stück gehört nicht uns."
    return None


def _open(db: Session, actor: UserProfile, found: Piece) -> Optional[Asset]:
    """Die Tür jeder Eingabe: das Recht und die Sperre des Journals (nie gleichzeitig mit dem Abschliessen)."""
    policy.require(actor, "costs")
    locks.xact(db, locks.JOURNAL, found.company_object_id)
    return read(db, [found]).get(found.id)


def _row(now: Optional[Asset], row_id: Optional[int]) -> Optional[PieceAsset]:
    if row_id is None:
        return None
    every = [*now.rows, *([now.out] if now.out else [])] if now else []
    row = next((r for r in every if r.id == row_id), None)
    if row is None:
        raise NotFound("Diesen Eintrag gibt es an dieser Anlage nicht (mehr).", field="replaces")
    return row


def enter(db: Session, actor: UserProfile, found: Piece, data: dict[str, Any]) -> PieceAsset:
    """►►► **Anschaffung oder Investition eintragen – oder berichtigen** (``replaces``). ◄◄◄ Ohne Wert gilt der
    Einstand aus der Lieferantenrechnung, ohne Satz der höchste der Klasse."""
    now = _open(db, actor, found)
    why = problem(db, found)
    if why:
        raise Conflict(why, code="asset")
    before = _row(now, data.get("replaces"))
    if before is not None and before.kind != "in":
        raise Invalid("Einen Abgang berichtigt ein Abgang.", field="replaces")
    if now is not None and now.end is not None and before is None:
        raise Conflict("Diese Anlage ist abgegangen – es kommt nichts mehr dazu.", code="asset")
    kind = str(data.get("asset_class") or "")
    value = _amount(data.get("value"), "value")
    value = pieces.costs(db, [found])[found.id] if value is None else value
    if value is None:
        raise Invalid("Zu diesem Stück gibt es keine Lieferantenrechnung – den Anschaffungswert eintragen "
                      "(netto, in Franken).", field="value")
    rate = _amount(data.get("rate"), "rate")
    rate = da.CLASSES[kind].rate if rate is None and kind in da.CLASSES else rate or Decimal(0)
    reason = str(data.get("reason") or "").strip() or None
    opening = _amount(data.get("opening"), "opening")
    da.assert_post(kind, value, rate, opening, reason)
    day: date = data["day"]
    if opening is not None and day.day != 1:
        raise Invalid("Ein Anfangsbestand steht am Ersten eines Monats, etwa 01.01.2027.", field="day")
    if day > clock.today() + timedelta(days=366):
        raise Invalid("In Betrieb höchstens in einem Jahr.", field="day")
    row = PieceAsset(piece_id=found.id, kind="in", asset_class=kind, day=day, value=value, rate=rate,
                     opening=opening, reason=reason, replaces_id=before.id if before else None, created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def retire(db: Session, actor: UserProfile, found: Piece, day: date, proceeds: Any,
           replaces: Optional[int] = None) -> PieceAsset:
    """►► **Der Abgang** – verkauft, eingetauscht, gestohlen: der Tag und der Nettoerlös (0, wenn nichts). Ein
    verschrottetes Stück geht von selbst ab. ◄◄"""
    now = _open(db, actor, found)
    before = _row(now, replaces)
    if now is None or not now.rows:
        raise Conflict("Dieses Stück ist keine Anlage.", code="asset")
    if now.end is not None and before is None:
        raise Conflict("Der Abgang ist schon eingetragen.", code="asset")
    if before is not None and before.kind != "out":
        raise Invalid("Eine Anschaffung berichtigt eine Anschaffung.", field="replaces")
    if day > clock.today():
        raise Invalid("Der Abgang liegt nicht in der Zukunft.", field="day")
    if day < now.rows[0].day:
        raise Invalid("Der Abgang liegt nicht vor der Inbetriebnahme.", field="day")
    got = _amount(proceeds, "proceeds") or Decimal(0)
    if got < 0:
        raise Invalid("Der Erlös ist 0 oder mehr.", field="proceeds")
    row = PieceAsset(piece_id=found.id, kind="out", day=day, value=got, replaces_id=before.id if before else None,
                     created_by=actor.id)
    db.add(row)
    db.flush()
    return row


def void(db: Session, actor: UserProfile, found: Piece, row_id: int, reason: Any) -> None:
    """Einen Eintrag entfernen – mit Grund; was schon gebucht ist, gleicht die nächste offene Periode aus."""
    now = _open(db, actor, found)
    row = _row(now, row_id)
    why = str(reason or "").strip()
    if not why or len(why) > 500:
        raise Invalid("Mit Grund – höchstens 500 Zeichen.", field="reason")
    db.add(PieceAsset(piece_id=found.id, kind="void", day=row.day, value=Decimal(0), reason=why,
                      replaces_id=row.id, created_by=actor.id))
    db.flush()


# ─── Buchen und lesen ───────────────────────────────────────────────────────────────────────────────

def _booked(db: Session, piece_ids: list[int]) -> dict[int, tuple[Decimal, Decimal]]:
    """Je Stück, was schon gebucht ist: (abgeschrieben, ausgebuchter Buchwert)."""
    out: dict[int, tuple[Decimal, Decimal]] = {i: (Decimal(0), Decimal(0)) for i in piece_ids}
    for b in db.query(AssetBooking).filter(AssetBooking.piece_id.in_(piece_ids)) if piece_ids else []:
        a, r = out[b.piece_id]
        out[b.piece_id] = (a + b.depreciation, r + b.retired)
    return out


def target(a: Asset, month: date) -> tuple[Decimal, Decimal]:
    """►► **Soll kumuliert** Ende ``month``: (abgeschrieben, Buchwert des Abgangs). ◄◄"""
    done = da.due(a.posts, month, a.end)
    away = a.end is not None and da.month_of(a.end) <= da.month_of(month)
    return done, (sum((da.cost_of(p) for p in a.posts), Decimal(0)) - done if away else Decimal(0))


def _steps(rows: list[Asset], closed: Optional[date], until: date) -> list[date]:
    """Die Stichtage, zu denen gebucht wird: jedes Jahresende dazwischen und ``until`` – kein Jahr trägt den Aufwand
    eines anderen."""
    first = (closed + timedelta(days=1)).year if closed is not None else min(
        [p.start.year for a in rows for p in a.posts], default=until.year)
    return [date(y, 12, 31) for y in range(first, until.year)] + [until]


def book(db: Session, actor: UserProfile, company: int, until: date) -> list[MoneyEvent]:
    """►►► **Die Abschreibung buchen**, bevor die Periode schliesst – je Jahr EIN Geldereignis, nur wenn es etwas zu
    buchen gibt. ◄◄◄ Gerufen unter der Sperre des Journals (``periods.close``)."""
    rows = of_company(db, company)
    closed = periods.closed_until(db, company)
    out: list[MoneyEvent] = []
    for day in _steps(rows, closed, until) if rows else []:
        have = _booked(db, [a.piece.id for a in rows])
        due = []
        for a in rows:
            done, away = target(a, day)
            row = (a.piece.id, done - have[a.piece.id][0], away - have[a.piece.id][1])
            if row[1] or row[2]:
                due.append(row)
        if not due:
            continue
        period = periods.month_of(day)
        gates.require("T13", closed, period)
        event = MoneyEvent(journal_no=journal.next_number(db, company), company_object_id=company, kind=KIND,
                           doc_date=day, tax_point=day, period=period, currency="CHF", created_by=actor.id)
        db.add(event)
        db.flush()
        db.add_all(AssetBooking(money_event_id=event.id, piece_id=i, depreciation=d, retired=r) for i, d, r in due)
        db.flush()
        out.append(event)
    return out


def of_year(db: Session, company: int, year: int) -> tuple[Decimal, Decimal]:
    """►► **Was ein Jahr trägt**: (Abschreibung, Buchwert abgegangener Anlagen) – das Gebuchte und, was bis heute
    offen dazukommt. ◄◄"""
    done = away = Decimal(0)
    for d, r in (db.query(AssetBooking.depreciation, AssetBooking.retired)
                 .join(MoneyEvent, MoneyEvent.id == AssetBooking.money_event_id)
                 .filter(MoneyEvent.company_object_id == company, MoneyEvent.period >= date(year, 1, 1),
                         MoneyEvent.period <= date(year, 12, 1))):
        done, away = done + d, away + r
    closed = periods.closed_until(db, company)
    last = min(date(year, 12, 1), clock.today().replace(day=1))
    if last.year < year or (closed is not None and last <= closed):
        return done, away
    rows = of_company(db, company)
    have = _booked(db, [a.piece.id for a in rows])
    before = date(year - 1, 12, 1)
    for a in rows:
        now = target(a, last)
        base = have[a.piece.id] if closed is not None and before <= closed else target(a, before)
        done, away = done + now[0] - base[0], away + now[1] - base[1]
    return done, away


def view(db: Session, actor: UserProfile, found: Piece) -> dict[str, Any]:
    """►► **Die Anlage an einem Stück** – Einträge, Buchwert heute, Betrag im Monat, der Abgang. ◄◄"""
    policy.require(actor, "costs")
    now = read(db, [found]).get(found.id)
    month = clock.today().replace(day=1)
    why = problem(db, found)
    base = {"problem": why, "proposal": pieces.costs(db, [found])[found.id], "rows": [], "end": None,
            "proceeds": None, "result": None, "out": None}
    if now is None or not now.rows:
        return {**base, "book_value": None, "month": None, "until": None}
    posts = now.posts
    ago = (month - timedelta(days=1)).replace(day=1)
    last = max(_ends(p) for p in posts)
    out = {**base, "rows": now.rows, "end": now.end, "out": now.out.id if now.out else None,
           "book_value": da.book_value(posts, month, now.end),
           "month": da.due(posts, month, now.end) - da.due(posts, ago, now.end),
           "until": None if now.end is not None else last}
    if now.end is not None:
        out["proceeds"] = now.out.value if now.out else Decimal(0)
        out["result"] = da.result(posts, now.end, out["proceeds"])
    return out


def _ends(post: da.Post) -> date:
    """Der letzte Monat, in dem der Posten abgeschrieben wird."""
    n = int((da.cost_of(post) * 1200 / (post.value * post.rate)).to_integral_value(rounding="ROUND_CEILING"))
    m = post.start.year * 12 + post.start.month - 1 + max(n, 1) - 1
    return date(m // 12, m % 12 + 1, 1)


def register(db: Session, actor: UserProfile, company: int, until: Optional[date] = None) -> dict[str, Any]:
    """►►► **Das Verzeichnis der Anlagen** an einem Stichtag (OR 958c Abs. 2) – je Stück Anschaffung, kumuliert,
    Buchwert; zusammen, was in der Bilanz steht. ◄◄◄"""
    policy.require(actor, "costs")
    sites.require_own(db, company)
    day = until or clock.today()
    rows = [a for a in of_company(db, company) if any(p.start <= day for p in a.posts)
            and (a.end is None or a.end > day)]
    names = record_labels.labels(db, [a.piece.object_id for a in rows])
    out = []
    for a in rows:
        posts = [p for p in a.posts if p.start <= day]
        kind = a.rows[0].asset_class or ""
        cost = sum((p.value for p in posts), Decimal(0))
        book_value = da.book_value(posts, day)
        out.append({"piece": a.piece.object_id, "name": names[a.piece.object_id].name
                    if a.piece.object_id in names else objects.obj_nr(a.piece.object_id),
                    "word": da.CLASSES[kind].word if kind in da.CLASSES else kind, "since": a.rows[0].day,
                    "cost": cost, "depreciated": cost - book_value, "book_value": book_value})
    return {"day": day, "rows": out, "cost": sum((r["cost"] for r in out), Decimal(0)),
            "book_value": sum((r["book_value"] for r in out), Decimal(0))}
