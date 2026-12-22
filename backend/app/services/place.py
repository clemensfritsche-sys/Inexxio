"""►►► **Der Ort der Leistung am Auftrag – Aufgaben und Ausfuhrnachweis** (E5 Runde 2, G). ◄◄◄

Die Regel selbst ist rein (``domain/vat_place``); ``services/money`` wendet sie an jeder Position an,
``services/invoices`` hält damit jedes Papier an. Hier stehen, was daraus zu tun bleibt:

* Aufgabe ``money-register:<Beleg>`` «Registrierung DE/AT nötig» – solange ein Auftrag ohne Rechnung so
  steht, dass INEXXIO sich in DE/AT registrieren müsste (Privatkunde mit Lieferung im Ausland, DDP mit Ware
  nach DE/AT; ``vat_place.REGISTER_*``). **Nur der Admin** (``rule="admin"``): es ist ein Entscheid über eine
  Steuerpflicht im Ausland (Inhaber H3: keine Registrierung geplant) – das Büro kann ihn nicht auflösen, nur
  der Admin mit dem Kunden (DAP statt DDP, Bestellung für die Firma, Auftrag zurückgeben).
* Feld **«Ausfuhrnachweis»** (``money.export_proof``) am Auftrag und Aufgabe ``money-export-proof:<Auftrag>``
  («Büro», wie jede Aufgabe am Geld): von der ersten gestellten Rechnung mit Ausfuhr (Code ``export``) bis ein
  Dokument im Feld liegt – nicht nach dem Storno und nicht, wenn jede solche Rechnung ganz gutgeschrieben ist. **Keine Umbuchung auf 8.1 %** – ohne Nachweis schuldet INEXXIO die MWST im Hundert
  (8.1/108.1); das sagt der Hinweis (``vat_place.HINT_PROOF``), dazu die Frist des Zolls von 60 Tagen.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core import reading
from ..domain import competences as comp
from ..domain import money, policy, vat_place
from ..domain.errors import NotFound
from ..models import Document, Order, UserProfile, Voucher
from . import fields, objects, requirements, tasks
from . import money as beleg

#: Das Feld des Ausfuhrnachweises am Auftrag (Veranlagungsverfügung Export aus Passar, früher e-dec).
EXPORT_PROOF = "money.export_proof"
#: Die Stelle im Auftrag (``data-todo``) – der Abschnitt «Geld».
PART = "geld"

#: Aufträge mit einer gestellten Rechnung mit Ausfuhr, **deren Ausfuhr noch steht** – nicht storniert und nicht
#: ganz gutgeschrieben (Netto ``export`` der Rechnung minus ihre Gutschriften zu diesem Code über 0 – **oder 0**: die
#: Proforma-Rechnung, E5b-2 A5, hat eine Zeile ``export`` 0.00 und braucht den Nachweis genauso) – ohne
#: Dokument im Feld «Ausfuhrnachweis»; der Tag der ersten solchen Rechnung. EINE Abfrage.
_PROOF_SQL = f"""
SELECT o.object_id AS order_nr, min(e.doc_date) AS first_day
  FROM money_events e
  JOIN money_lines l ON l.money_event_id = e.id AND l.tax_code = '{vat_place.EXPORT}'
  JOIN vouchers v ON v.id = e.voucher_id
  JOIN orders o ON o.id = v.order_id
 WHERE e.kind IN ({", ".join(f"'{k}'" for k in money.INVOICE_KINDS)})
   AND (CAST(:order AS bigint) IS NULL OR o.object_id = :order)
   AND NOT EXISTS (SELECT 1 FROM cancellations c WHERE c.voucher_id = v.id)
   AND (l.net = 0
        OR l.net > coalesce((SELECT sum(cl.net) FROM money_events c
                               JOIN money_lines cl ON cl.money_event_id = c.id AND cl.tax_code = l.tax_code
                              WHERE c.kind = '{money.CREDIT}' AND c.credits_id = e.id), 0))
   AND NOT EXISTS (SELECT 1 FROM document_refs r
                    WHERE r.object_id = o.object_id AND r.field = '{EXPORT_PROOF}' AND r.is_active)
 GROUP BY o.object_id
"""


def _proof_tasks(db: Session, order: Optional[int] = None) -> list[tasks.Task]:
    """«Ausfuhrnachweis ablegen» – je Auftrag, ab der ersten Rechnung mit Ausfuhr, bis das Dokument da ist
    (mit ``order`` nur dieser Auftrag)."""
    return [tasks.Task(key=f"money-export-proof:{r['order_nr']}", object_id=r["order_nr"], part=PART,
                       competence=comp.BUERO, since=tasks.start_of(r["first_day"]))
            for r in db.execute(text(_PROOF_SQL), {"order": order}).mappings()]


def _register_tasks(db: Session) -> list[tasks.Task]:
    """«Registrierung DE/AT nötig» – je Beleg mit Positionen, ohne Rechnung und nicht storniert, dessen Ort
    der Leistung eine Registrierung verlangte (``vat_place.order_halt`` mit ``register``)."""
    rows = db.execute(text("""
        SELECT v.id AS voucher, min(l.created_at) AS since
          FROM vouchers v JOIN voucher_lines l ON l.voucher_id = v.id AND l.is_active
         WHERE v.order_id IS NOT NULL AND v.direction = 'in'
           AND NOT EXISTS (SELECT 1 FROM cancellations c WHERE c.voucher_id = v.id)
           AND NOT EXISTS (SELECT 1 FROM money_events e WHERE e.voucher_id = v.id
                            AND e.kind = ANY(:kinds))
         GROUP BY v.id"""), {"kinds": list(money.INVOICE_KINDS)}).mappings().all()
    out = []
    reading.expect("voucher", (r["voucher"] for r in rows))
    vouchers = {v.id: v for v in db.query(Voucher).filter(Voucher.id.in_([r["voucher"] for r in rows]))} if rows else {}
    orders = {o.id: o for o in db.query(Order).filter(Order.id.in_({v.order_id for v in vouchers.values()}))} if rows else {}
    beleg.expect(orders.values())
    for r in rows:
        voucher = vouchers[r["voucher"]]
        order = orders[voucher.order_id]
        halt = beleg.place_problem(db, order, voucher)
        if halt is not None and halt.register:
            out.append(tasks.Task(key=f"money-register:{voucher.id}", object_id=order.object_id, part=PART,
                                  competence=None, since=r["since"], rule="admin"))
    return out


def _proof(db: Session, actor: UserProfile, doc: Document, object_id: int, part: Optional[str],
           extra: dict[str, Any]) -> Optional[str]:
    """Das Feld «Ausfuhrnachweis» – nur an einem Auftrag mit Ausfuhr; wer Geld bucht (``money.payment``)."""
    policy.require(actor, "money.payment")
    order = db.query(Order).filter(Order.object_id == object_id).first()
    if order is None:
        raise NotFound(f"{objects.obj_nr(object_id)} ist kein Auftrag – der Ausfuhrnachweis gehört an den "
                       f"Auftrag der Rechnung.")
    return None


def proof_open(db: Session, order: Order) -> bool:
    """Fehlt am Auftrag der Ausfuhrnachweis zu einer gestellten Rechnung mit Ausfuhr? (dieselbe Abfrage)"""
    return bool(_proof_tasks(db, order.object_id))


#: Der Satz der Anforderung «Ausfuhrnachweis» (E5b-2, A5) – die KI liest Nummer und Datum der Veranlagungsverfügung ab.
PROOF_SENTENCE = ("Die Veranlagungsverfügung Export (aus Passar) zum Auftrag {order} – sie belegt, dass die Ware die "
                  "Schweiz verlassen hat.")
PROOF_FIELDS = ("Nummer der Veranlagungsverfügung", "Datum")


def _proof_requirements(db: Session, viewer: UserProfile) -> list[requirements.Requirement]:
    """►► **Der Ausfuhrnachweis als Anforderung** (A5) – je offene Aufgabe ``money-export-proof`` dieselbe Zeile
    (``_PROOF_SQL``), gelesen wie eine Quittung: wer ihn ablegt, bekommt Nummer und Datum abgelesen
    (``reading.propose``). Nur wer Geld bucht (``money.payment``). ◄◄"""
    if not policy.may(viewer, "money.payment"):
        return []
    return [requirements.Requirement(
        key=f"{EXPORT_PROOF}:{t.object_id}", label="Ausfuhrnachweis fehlt",
        sentence=PROOF_SENTENCE.format(order=objects.obj_nr(t.object_id)), fields=PROOF_FIELDS,
        object_id=t.object_id, part=None, field=EXPORT_PROOF) for t in _proof_tasks(db)]


tasks.source(lambda db, staff, now: _proof_tasks(db) + _register_tasks(db))
requirements.source(_proof_requirements)
fields.handler(EXPORT_PROOF, _proof)
