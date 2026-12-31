"""►►► **Kein Auftrag verstummt** – was am Auftrag als Nächstes an uns liegt (Runde A, 22.12.2026). ◄◄◄

Ein offener Auftrag hat immer eines von beiden: **eine Aufgabe** oder **einen Satz, worauf er wartet**. Die Aufgaben am
Ablauf (Schritte, Prüfung, Schluss, Material …) kennt jeder Teil selbst; hier stehen die zwei, die keiner kannte:

* ``money-next:<Auftrag>:<Stufe>`` (Büro, Abschnitt «Geld») – die Stufe der Verrechnung, an der **wir** dran sind:
  Offerte stellen (auch: nachfassen, wenn sie abgelaufen, verändert oder abgelehnt ist) · Anzahlungsrechnung stellen ·
  Rechnung stellen · nach einem Widerruf der Kundschaft nur noch: stornieren. Die Stufe sagt ``offers.stage`` – dieselbe Funktion wie der Hauptknopf. Die Rechnung ist dran, sobald
  die Arbeit fertig und jedes Stück abgeschlossen ist; ohne Arbeit nach «Fertig bis» (sonst sofort), bei einer
  Wiederholung an ihrem Tag. «Wartet auf die Zusage» und «wartet auf die Zahlung» sind Warten, keine Aufgabe.
* ``pieces:<Auftrag>`` (Lager, Abschnitt «Stücke») – ein Auftrag, der mit Stücken beginnt, hat noch keines (und das Geld vorher ist
  da): anlegen oder greifen, davor ist kein Schritt dran; oder ein stornierter hält noch welche fest.

Nichts wird gespeichert. ``standing`` ist die Auskunft über einen Auftrag; ihr Wächter ist
``tests/test_kein_auftrag_verstummt.py``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import competences as comp
from ..domain import money
from ..models import Order, OrderPiece, Voucher
from . import finish, offers, steps, tasks, withdrawal
from . import money as beleg

KEY, PIECES_KEY, PIECES_PART = "money-next:{order}:{stage}", "pieces:{order}", "stuecke"


@dataclass(frozen=True)
class Standing:
    """Wie ein Auftrag dasteht: zu Ende · etwas liegt an uns (``stage``: ``offer`` · ``deposit`` · ``invoice`` ·
    ``cancel`` · ``pieces``, ab ``since``) · er wartet (``waits``). Alles leer: der Ablauf ist dran und hat seine Aufgaben selbst."""

    ended: bool = False
    stage: Optional[str] = None
    since: Optional[datetime] = None
    waits: Optional[str] = None


def workless(got: steps.Loaded) -> bool:
    """Weder Schritte noch Stücke – nichts daran wird «fertig», es bleibt nur das Geld."""
    return not got.steps and got.prog.units == [None]


def _worked(db: Session, order: Order, got: steps.Loaded) -> Optional[datetime]:
    """Wann die Arbeit fertig wurde (die jüngste Tatsache) – ``None``: sie ist es nicht."""
    if workless(got) or not (got.prog.finished and finish.complete(db, order, got)):
        return None
    done = [r.created_at for r in finish.rows_of(db, order)] + [f.created_at for f in got.facts]
    return max(done, default=order.created_at)


def _first_day(order: Order) -> Optional[date]:
    """Ohne Arbeit: ab welchem Tag die Rechnung dran ist – ``None``: sofort."""
    if order.loop_to is not None:
        return order.loop_on
    if order.due is not None:
        return order.due + timedelta(days=1)
    return order.not_before


def _offer_since(db: Session, order: Order, voucher: Optional[Voucher]) -> datetime:
    """Seit wann eine Offerte fehlt: abgelehnt · abgelaufen · verändert, sonst seit es den Auftrag gibt."""
    last = offers.current(db, voucher)
    if last is None:
        return order.created_at
    no = offers.rejection_of(db, last)
    if no is not None:
        return no.at
    if last.valid_until < clock.today():
        return tasks.start_of(last.valid_until)
    return max([last.created_at, *(ln.updated_at for ln in beleg.lines_of(db, voucher))])


def holds_pieces(db: Session, order: Order) -> bool:
    """Hält der Auftrag noch Stücke fest?"""
    return bool(reading.one("order", "holds", order.id, lambda ids: {o: True for (o,) in db.query(
        OrderPiece.order_id).filter(OrderPiece.order_id.in_(ids), OrderPiece.released_at.is_(None)).distinct()}))


def standing(db: Session, order: Order, got: Optional[steps.Loaded] = None) -> Standing:
    """►►► **Wie dieser Auftrag dasteht** – was an uns liegt, worauf er wartet, oder dass er zu Ende ist. ◄◄◄"""
    voucher = beleg.voucher_of(db, order)
    gone = beleg.cancellation_of(db, voucher)
    if gone is not None:
        return Standing(stage="pieces", since=gone.created_at) if holds_pieces(db, order) else Standing(ended=True)
    got = got or steps.load(db, order)
    stage = offers.stage_of(db, order, voucher)
    if stage == "cancel":
        return Standing(stage=stage, since=withdrawal.of(db, offers.acceptance_of(db, voucher)).at)
    if stage == "offer":
        return Standing(stage=stage, since=_offer_since(db, order, voucher))
    if stage == "accept" and (workless(got) or offers.order_lock(db, order)):
        return Standing(waits="Wartet auf die Zusage.")
    if stage == "deposit":
        yes = offers.acceptance_of(db, voucher)
        return Standing(stage=stage, since=yes.at if yes is not None else order.created_at)
    lock = offers.order_lock(db, order)
    empty = got.begin is not None
    # Ohne Arbeit, «Fertig bis» vorbei, Anzahlung gestellt und nicht bezahlt: die Schlussrechnung ist trotzdem dran (D2).
    late = workless(got) and not empty and stage == "invoice" and order.due is not None and order.due < clock.today()
    if lock and not late:
        return Standing(waits=lock)
    if empty and beleg.issued(db, voucher) and finish.spent(db, got, order):
        return Standing(ended=True)
    if empty:
        day = order.not_before
        return Standing(stage="pieces", since=max(order.created_at, tasks.start_of(day)) if day else order.created_at)
    return _bill(db, order, got, stage)


def turn(db: Session, order: Order, money_view: dict[str, Any]) -> Optional[str]:
    """►►► **Was jetzt dran ist**, soweit es Geld oder Stücke sind ◄◄◄ (``MoneyOut.turn``): die Stufe, die an uns liegt (``standing``,
    dieselbe wie die Aufgabe), sonst was offen ist – zu viel bezahlt, die Zusage, eine gestellte Rechnung. ``None``: der
    Ablauf ist dran, oder nichts. Der Hauptknopf (``next``) nennt dagegen die nächste Stufe, auch wenn sie noch wartet."""
    now = standing(db, order)
    if now.stage is not None and not (money_view["cancelled"] and money_view["may_refund"]):
        return now.stage
    if money_view["may_refund"]:
        return "refund"
    if money_view["next"] == "accept":
        return "accept"
    owed = sum((Decimal(i["open"] or 0) for i in money_view["invoices"]), Decimal(0))
    return "pay" if owed > money.TOLERANCE else None


def _bill(db: Session, order: Order, got: steps.Loaded, stage: Optional[str]) -> Standing:
    """Ist die Rechnung dran? – nach der Arbeit, ohne Arbeit an ihrem Tag."""
    worked = _worked(db, order, got)
    if stage == "accept" and worked is not None:
        return Standing(waits="Wartet auf die Zusage.")
    if stage != "invoice":
        return Standing(ended=workless(got) or worked is not None)
    if not workless(got):
        return Standing(stage=stage, since=worked) if worked is not None else Standing()
    day = _first_day(order)
    if day is None:
        yes = offers.acceptance_of(db, beleg.voucher_of(db, order))
        return Standing(stage=stage, since=yes.at if yes is not None else order.created_at)
    if day > clock.today():
        return Standing(waits=f"Die Rechnung ist ab dem {clock.day(day)} dran.")
    return Standing(stage=stage, since=tasks.start_of(day))


#: Die Aufträge, an denen Geld oder Stücke noch offen sein können – verrechnete und losgelassene fallen weg.
_OPEN_SQL = text("""
SELECT o.id FROM orders o
  LEFT JOIN vouchers v ON v.order_id = o.id AND v.party_object_id = o.party_object_id AND v.direction = 'in'
  LEFT JOIN cancellations c ON c.voucher_id = v.id
 WHERE CASE WHEN c.id IS NOT NULL
            THEN EXISTS (SELECT 1 FROM order_pieces p WHERE p.order_id = o.id AND p.released_at IS NULL)
            ELSE NOT EXISTS (SELECT 1 FROM money_events e WHERE e.voucher_id = v.id AND e.kind = :final)
                 OR EXISTS (SELECT 1 FROM withdrawals w WHERE w.voucher_id = v.id) END
""")


def _task(order: Order, now: Standing) -> Optional[tasks.Task]:
    if now.stage is None or now.since is None:
        return None
    if now.stage == "pieces":
        return tasks.Task(key=PIECES_KEY.format(order=order.object_id), object_id=order.object_id, part=PIECES_PART,
                          competence=comp.LAGER, since=now.since)
    return tasks.Task(key=KEY.format(order=order.object_id, stage=now.stage), object_id=order.object_id,
                      part=offers.PART, competence=comp.BUERO, since=now.since)


def _tasks(db: Session) -> list[tasks.Task]:
    """►► **Die Aufgaben** – je Auftrag höchstens eine. ◄◄"""
    ids = [i for (i,) in db.execute(_OPEN_SQL, {"final": money.INVOICE})]
    rows = db.query(Order).filter(Order.id.in_(ids)).order_by(Order.id).all() if ids else []
    beleg.expect(rows)
    return [t for t in (_task(o, standing(db, o)) for o in rows) if t is not None]


tasks.source(lambda db, staff, now: _tasks(db))
