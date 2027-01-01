"""►►► **«Schritt dazu, nur hier» – EINE Stelle** (R86, U138). ◄◄◄

Mitten im Auftrag zeigt sich, dass noch etwas zu tun ist. Der Schritt gilt nur in diesem Auftrag und ist eine Abweichung
(``order_deviations`` ``added``: Grund, Name, Platz und Inhalt); die Vorlage ändert sich nicht, und der nächste Auftrag hat ihn
nicht. Er trägt eine feste Nummer ab ``domain/steps.ADDED`` und steht über ``steps.load`` überall, wo Schritte stehen.

* **Wo**: nur, wo danach an keinem Stück etwas erledigt oder nicht nötig ist (``ds.place_problem``).
* **Für wen**: für jedes Stück, das noch nicht abgeschlossen ist; ein abgeschlossenes bleibt, wie es ist (``steps._progress``).
* **Doch nicht nötig**: «Nicht nötig» mit Grund, mit Prüfpunkten zu zweit (T8) – es gibt keinen Löschweg.
* **Geld**: «verrechnen?» wie bei «anders gemacht» (``checking.bill``), nur solange sich die Positionen noch ändern lassen.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from ..core import locks
from ..domain import going_out, order_states
from ..domain import steps as ds
from ..domain import template as tpl
from ..domain.errors import Conflict, Invalid
from ..models import Order, OrderDeviation, UserProfile
from . import objects, step_documents, steps, uses


def closed_problem(db: Session, order: Order, got: steps.Loaded) -> Optional[str]:
    """Warum an diesem Auftrag nirgends ein Schritt dazukommt. Das Geld vorher (T2) hält das Arbeiten, nicht das Planen."""
    from . import order_status
    nr = objects.obj_nr(order.object_id)
    if got.bare:
        return f"Der Auftrag {nr} ist eine Mietperiode – er hat keine Schritte."
    state = order_status.of(db, [order])[order.id]
    if order_states.ended(state):
        return f"Der Auftrag {nr} ist {'storniert' if state == order_states.STORNIERT else 'fertig'} – es kommt kein Schritt mehr dazu."
    if len(got.steps.numbers) >= tpl.STEPS_MAX:
        return f"Höchstens {tpl.STEPS_MAX} Schritte."
    return None


def charge_problem(db: Session, order: Order) -> Optional[str]:
    """Warum «verrechnen?» hier keine Antwort hätte – die Positionen ändern sich nicht mehr (``money.edit_problem``)."""
    from . import money
    return money.edit_problem(db, order, money.voucher_of(db, order))


def shown(db: Session, order: Order, got: steps.Loaded) -> dict[str, Any]:
    """Wo das «+» steht, und ob es «verrechnen?» fragt – Auskunft; das Tor ist ``add``."""
    if closed_problem(db, order, got) is not None:
        return {}
    new, now = ds.next_number(got.steps), going_out.after_check(got.steps.steps)

    def hint(after: int) -> Optional[str]:
        """Der Hinweis der Vorlage, wenn erst dieser Schritt ihn auslöst – er steht nach der letzten Prüfung."""
        said = going_out.after_check(got.steps.with_step(after, new, {"what": "Neuer Schritt"}).steps)
        return said if said != now else None
    return {"may_charge": charge_problem(db, order) is None, "places": [
        {"after": n, "hint": hint(n)} for n in ds.free_after(got.steps, steps._as_facts(got.facts))]}


def _content(db: Session, actor: UserProfile, raw: dict[str, Any]) -> dict[str, Any]:
    """Der Schritt, geprüft wie an der Vorlage beim Freigeben – die Felder heissen hier ``step.…``."""
    try:
        step = tpl.added_step(raw)
        uses.assert_release(db, {"steps": [step]})
        step_documents.assert_release(db, actor, {"steps": [step]})
    except Invalid as exc:
        said = exc.detail.removeprefix("Schritt 1: ").removeprefix("Schritt 1, ")
        raise Invalid(said, field=(exc.field or "step").replace("content.steps.0", "step")) from exc
    return step


def add(db: Session, actor: UserProfile, order: Order, data: Any) -> OrderDeviation:
    """►►► **Der Schritt kommt dazu** – der Reihe nach je Auftrag, mit Grund und eigener Nummer. ◄◄◄"""
    locks.xact(db, locks.STEP, order.object_id)
    got = steps.load(db, order)
    why = closed_problem(db, order, got)
    if why:
        raise Conflict(why, code="step_closed")
    why = ds.place_problem(got.steps, steps._as_facts(got.facts), data.after)
    if why:
        raise Conflict(why, code="step_place", field="after")
    reason = steps._reason(data.reason)
    if reason is None:
        raise Invalid("Warum kommt der Schritt dazu? Ein Satz genügt.", field="reason")
    step = _content(db, actor, data.step)
    if data.money and (why := charge_problem(db, order)) is not None:
        raise Conflict(why, code="bill", field="money")
    row = OrderDeviation(order_id=order.id, kind="added", step=ds.next_number(got.steps), after_step=data.after, content=step,
                         reason=reason, money=bool(data.money), created_by=actor.id)
    db.add(row)
    db.flush()
    return row
