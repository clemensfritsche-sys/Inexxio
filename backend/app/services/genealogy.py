"""**Woraus besteht ein Stück – und worin steckt es?** Beides aus dem Log abgeleitet.

Es gibt hier **kein Feld, keine Tabelle und keine Beziehung**. Die Stückliste ist eine
Frage an den Ereignis-Log, und die Antwort lautet:

    Die Stückliste eines Stücks = alle Einzelinstanzen, die einen Auftrag, an dem dieses
    Stück beteiligt war, mit dem Zustand ``Verbaut`` verlassen haben.

**Warum aus dem Log und nicht aus dem heutigen Zustand.** Ein verbautes Stück ist
**aufhebbar** (``statuses.VERBAUT``): eine Demontage holt es zurück, und es steht danach
wieder auf ``Freigegeben``. Läse die Stückliste den Zustand, verschwände das Zahnrad damit
**rückwirkend** aus der Vergangenheit des Getriebes – und ein Nachweis, der sich
nachträglich ändert, ist keiner. Der Log ist append-only; was verbaut *war*, bleibt verbaut
gewesen. Ob es noch drinsteckt, ist eine **zweite** Frage, und die beantwortet der
heutige Zustand (``still_in``).

Das ist dieselbe Regel wie im Prozessbild (§8.1a): *eine Ansicht der Vergangenheit darf
keine bewegliche Grösse lesen.*

**Und sie ist exakt, weil sie AUFGESCHRIEBEN wird.** Der ``verbaut``-Eintrag einer
Komponente trägt im Payload, **worin** sie verbaut wurde (``into``, gesetzt von
``services/consumption``). Das ist keine gespeicherte Kante Stück→Stück und kein Feld am
Datensatz: der Log hält fest, was passiert ist, und was passiert ist, war «dieses Stück
ging in jenes». Eine Spalte ``into_instance_id`` wäre die zweite Wahrheit daneben – und
sie würde bei einer Demontage rückwirkend geleert, womit die Vergangenheit des Getriebes
verschwände.

Der Auftrag steht immer dabei – als Herkunft der Zuordnung.
"""

from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..domain import statuses as st
from ..models import Article, Instance, InstanceUnit, Order, ProcessEvent


def _orders_of(db: Session, unit_ids: list[int]) -> dict[int, set[int]]:
    """Je Stück die Aufträge, an denen es beteiligt war — aus dem Log."""
    if not unit_ids:
        return {}
    out: dict[int, set[int]] = {}
    for uid, oid in db.execute(
        select(ProcessEvent.instance_unit_id, ProcessEvent.order_id)
        .where(ProcessEvent.instance_unit_id.in_(unit_ids))
        .distinct()
    ).all():
        out.setdefault(int(uid), set()).add(int(oid))
    return out


#: **Ein Eintrag zählt als «ging hinein»**, wenn er verbaut hat – oder eine Menge aus einem Stück
#: mit Inhalt entnahm (``amount``: die Rolle blieb, 540 mm gingen ins Produkt).
def _went_in():
    return or_(ProcessEvent.status_after == st.VERBAUT,
               ProcessEvent.payload.has_key(_AMOUNT))


_AMOUNT = "amount"


def _consumed_in(db: Session, order_ids: set[int]) -> dict[int, list[tuple[int, int]]]:
    """Je Auftrag die Stücke, die ihn als ``Verbaut`` verlassen haben oder aus denen eine Menge
    entnommen wurde – **und worin** (``into``, die Nummer des Produkt-Stücks aus dem Log)."""
    if not order_ids:
        return {}
    out: dict[int, list[tuple[int, int]]] = {}
    for oid, uid, into in db.execute(
        select(
            ProcessEvent.order_id,
            ProcessEvent.instance_unit_id,
            ProcessEvent.payload["into"].astext,
        )
        .where(ProcessEvent.order_id.in_(order_ids), _went_in(),
               ProcessEvent.payload.has_key("into"))
        .distinct()
    ).all():
        out.setdefault(int(oid), []).append((int(uid), int(into)))
    return out


def _amounts(db: Session, order_ids: set[int]) -> dict[tuple[int, int, int], str]:
    """Die entnommenen Mengen je (Auftrag, Stück, Produkt) – «540» aus Rolle A in Geschenk 17."""
    if not order_ids:
        return {}
    return {
        (int(oid), int(uid), int(into)): amount
        for oid, uid, into, amount in db.execute(
            select(ProcessEvent.order_id, ProcessEvent.instance_unit_id,
                   ProcessEvent.payload["into"].astext,
                   ProcessEvent.payload[_AMOUNT].astext)
            .where(ProcessEvent.order_id.in_(order_ids), ProcessEvent.payload.has_key(_AMOUNT))
        ).all()
    }


def _parts_in(consumed: dict[int, list[tuple[int, int]]],
              order_id: int, unit_id: int) -> list[int]:
    """Die Teile **dieses** Stücks aus diesem Auftrag – die Einträge, deren ``into`` es
    nennt."""
    return [uid for uid, into in consumed.get(order_id, ()) if into == unit_id]


def parts_counts(db: Session, unit_ids: list[int]) -> dict[int, int]:
    """**Wie viele Teile stecken in diesem Stück?** — für eine ganze Seite auf einmal.

    Zwei Abfragen, unabhängig von der Zahl der Stücke: die Liste der Nummern will nur
    wissen, **ob** es etwas aufzuklappen gibt. Ein Zähler je Zeile wäre bei einer
    5000er-Charge fünftausend Abfragen.
    """
    orders = _orders_of(db, unit_ids)
    consumed = _consumed_in(db, {o for s in orders.values() for o in s})
    return {
        uid: sum(len(_parts_in(consumed, oid, uid)) for oid in orders.get(uid, ()))
        for uid in unit_ids
    }


def _describe(db: Session, unit_ids: list[int]) -> dict[int, dict]:
    """Nummer · Artikel · heutiger Zustand je Stück — eine Abfrage über drei Tabellen."""
    if not unit_ids:
        return {}
    rows = db.execute(
        select(
            InstanceUnit.id, InstanceUnit.suffix, InstanceUnit.status,
            Instance.object_id, Article.name, Article.object_id, Article.unit,
        )
        .join(Instance, Instance.id == InstanceUnit.instance_id)
        .join(Article, Article.id == Instance.article_id)
        .where(InstanceUnit.id.in_(unit_ids))
    ).all()
    return {
        int(uid): {
            "unit_id": int(uid),
            "number": f"{int(inst_nr)}-{int(suffix)}",
            "status": status,
            "article_name": name,
            "article_object_id": int(art_nr) if art_nr else None,
            "unit": unit,
        }
        for uid, suffix, status, inst_nr, name, art_nr, unit in rows
    }


def parts_of(db: Session, unit: InstanceUnit) -> list[dict]:
    """**Die Stückliste** – was in diesem Stück steckt, je Eintrag mit seinem Auftrag.

    ``still_in`` sagt, ob das Teil **heute noch** drin ist: der Log sagt «wurde verbaut»,
    der Zustand sagt «ist es noch». Ein ausgebautes Teil bleibt darum in der Liste und
    wird als ausgebaut gezeigt – die Vergangenheit wird nicht gelöscht, sie bekommt eine
    Fortsetzung.
    """
    orders = _orders_of(db, [unit.id]).get(unit.id, set())
    consumed = _consumed_in(db, orders)
    pairs = [
        (oid, uid)
        for oid in sorted(orders)
        for uid in sorted(_parts_in(consumed, oid, unit.id))
    ]
    facts = _describe(db, [uid for _, uid in pairs])
    numbers = _order_numbers(db, {oid for oid, _ in pairs})
    amounts = _amounts(db, {oid for oid, _ in pairs})
    out = []
    for oid, uid in pairs:
        if uid not in facts:
            continue
        amount = amounts.get((oid, uid, unit.id))
        # Eine Entnahme ist nie «noch drin» – die Menge ist im Produkt, das Stück im Regal.
        out.append({**facts[uid], "order_object_id": numbers.get(oid),
                    "amount": _shown(amount, facts[uid]["unit"]),
                    "still_in": amount is None and facts[uid]["status"] == st.VERBAUT})
    return out


def built_into(db: Session, unit: InstanceUnit) -> list[dict]:
    """**Worin steckt dieses Stück?** – die Gegenrichtung der Stückliste.

    Je Auftrag **genau ein** Stück – das, das der Log nennt (``into``).
    """
    built = _left_as_built(db, unit.id)
    own_unit = _describe(db, [unit.id]).get(unit.id, {}).get("unit") or ""
    # Alles in zwei Abfragen – nicht zwei je Auftrag.
    facts = _describe(db, [into for into, _ in (p for ps in built.values() for p in ps)])
    numbers = _order_numbers(db, set(built))
    return [{"order_object_id": numbers.get(oid),
             "products": [{**facts[into], "amount": _shown(amount, own_unit)}
                          for into, amount in built[oid] if into in facts]}
            for oid in sorted(built)]


def _left_as_built(db: Session, unit_id: int) -> dict[int, list[tuple[int, Optional[str]]]]:
    """Die Aufträge, in denen dieses Stück verbaut wurde (genau ein Produkt) oder Mengen
    abgab (eine Rolle: ein Produkt je Entnahme) — **worin** und wie viel."""
    out: dict[int, list[tuple[int, Optional[str]]]] = {}
    for oid, into, amount in db.execute(
        select(ProcessEvent.order_id, ProcessEvent.payload["into"].astext,
               ProcessEvent.payload[_AMOUNT].astext)
        .where(ProcessEvent.instance_unit_id == unit_id, _went_in(),
               ProcessEvent.payload.has_key("into"))
        .order_by(ProcessEvent.id)
    ).all():
        out.setdefault(int(oid), []).append((int(into), amount))
    return out


def _shown(amount: Optional[str], unit: str) -> Optional[str]:
    """Eine entnommene Menge, wie ein Mensch sie liest (``domain/content.show``)."""
    from decimal import Decimal

    from ..domain import content
    return None if amount is None else content.show(Decimal(amount), unit)


def _order_numbers(db: Session, order_ids: set[int]) -> dict[int, Optional[int]]:
    if not order_ids:
        return {}
    return {
        int(o.id): int(o.object_id)
        for o in db.query(Order).filter(Order.id.in_(order_ids)).all()
    }
