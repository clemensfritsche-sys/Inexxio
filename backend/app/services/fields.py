"""►►► **Die Pflichtfelder – ein Dokument in ein Feld eines Datensatzes.** ◄◄◄

Regel 6: Ein Pflichtfeld ist änderbar, nie leer. Gesetzt wird es **in derselben Transaktion
wie die Freigabe** (``documents.file``) oder später mit einem schon freigegebenen Dokument
(``documents.set_field``) – nie zweistufig, sonst stünde ein Arztzeugnis für einen Moment
ohne seine Referenz da (und damit für jedes Personal sichtbar).

Je Feld steht hier, **wer** es setzen darf und **was** es am Datensatz auslöst. Die Regel
«änderbar, nie leer» steht nur einmal: in ``documents.set_field``.
"""

from __future__ import annotations

from typing import Any, Callable, Optional

from sqlalchemy.orm import Session

from ..models import Document, Instance, Order, ProcessStep, UserProfile
from . import documents, objects, people
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain import policy


def _id_of(part: Optional[str], kind: str) -> int:
    try:
        head, value = (part or "").split(":", 1)
        if head != kind:
            raise ValueError
        return int(value)
    except ValueError:
        raise Invalid(f"«{part}» ist kein Teil der Art «{kind}».")


def _voucher(db: Session, object_id: int, part: Optional[str]):
    from . import voucher as vs
    step_id = _id_of(part, "step")
    order = db.query(Order).filter(Order.object_id == object_id).first()
    step = db.query(ProcessStep).filter(ProcessStep.id == step_id).first()
    row = vs.of_step(db, step_id) if step is not None else None
    if order is None or step is None or step.order_id != order.id or row is None:
        raise NotFound("Dieses Zahlungsmodul gibt es nicht.")
    return order, step, row


def _original(db: Session, actor: UserProfile, doc: Document, object_id: int,
              part: Optional[str], extra: dict[str, Any]) -> None:
    """Die Lieferantenrechnung im Zahlungsmodul (Ausgabe). Vor dem Buchen steht sie nur im
    Feld (das Modul füllt seine Felder daraus vor); nach dem Buchen ist es ein Ändern – weicht
    der Betrag ab, wird es mit Grund angenommen, gebucht wird nie neu von selbst."""
    from ..domain import voucher as vo
    from . import voucher_input as va
    _order, _step, row = _voucher(db, object_id, part)
    if vo.of(row.direction).collects:
        raise Conflict("Eine Lieferantenrechnung gibt es nur bei einer Ausgabe.")
    if row.stage not in (vo.AGREED, vo.BILLED):
        raise Conflict("Die Rechnung kommt erst nach der Zusage.")
    if row.stage == vo.BILLED:
        note = " ".join(str(extra.get("note") or "").split())[:200]
        amount = extra.get("amount")
        if amount is not None and row.amount is not None and va.amount_of(amount, row.currency, field="amount") != row.amount:
            if not note:
                raise Invalid("Der Betrag weicht vom gebuchten ab – so annehmen geht nur mit Grund.")
            row.deviation_note = note


def _export(db: Session, actor: UserProfile, doc: Document, object_id: int,
            part: Optional[str], extra: dict[str, Any]) -> None:
    from ..domain import voucher as vo
    _order, _step, row = _voucher(db, object_id, part)
    if row.stage != vo.BILLED:
        raise Conflict("Der Ausfuhrnachweis kommt nach der Rechnung.")


def _proof(db: Session, actor: UserProfile, doc: Document, object_id: int,
           part: Optional[str], extra: dict[str, Any]) -> str:
    """Der Nachweis einer Absenz: nur das Dokument, keine zweite Ablage. Die Referenz zeigt auf
    die **Wurzel der Ersatzkette** (``time:<Id>``) – «Ende ändern» schreibt die Absenz neu,
    der Nachweis bleibt. Ein Nachweis lässt sich jederzeit nachreichen (auch abgeschlossen)."""
    from . import timekeeping
    absence = _id_of(part, "time")
    person = people.by_object_id(db, object_id)
    if person is None or not timekeeping.may_see(actor, person):
        raise NotFound("Diese Zeiterfassung gibt es nicht.")
    book = timekeeping.load(db, person)
    row = next((a for a in timekeeping.absences(book) if a.id == absence), None)
    if row is None:
        raise NotFound(f"Die Absenz «{absence}» gibt es nicht (mehr).")
    return f"{timekeeping.PROOF_PART}{book.root(row)}"


def _photo(db: Session, actor: UserProfile, doc: Document, object_id: int,
           part: Optional[str], extra: dict[str, Any]) -> None:
    """Ein Bild der Datenerfassung – es hängt am Stück und erscheint bei seiner Instanz."""
    if db.query(Instance.id).filter(Instance.object_id == object_id).first() is None:
        raise NotFound("Diese Instanz gibt es nicht.")
    number = (part or "").split(":", 1)[-1]
    if not (part or "").startswith("unit:") or not number.startswith(objects.obj_nr(object_id)):
        raise Invalid(f"«{part}» ist kein Stück dieser Instanz.")


def _company(db: Session, actor: UserProfile, doc: Document, object_id: int,
             part: Optional[str], extra: dict[str, Any]) -> None:
    """AGB und Datenschutz einer eigenen Gesellschaft – setzt nur der Admin."""
    from . import sites
    policy.require(actor, "company.legal")
    sites.require_own(db, object_id)


def _staff(want: str) -> "Handler":
    """Anstellung und Personalangaben (Lohn D1): der Arbeitsvertrag an ``staff:<Id des
    Vertrags>`` (nur der Admin), der Ausweis an ``staff:permit``, die Verfügung einer
    Familienzulage an ``staff:allowance-<Kind>`` (nur der Admin). Sehen nur Person und Admin:
    privater Teil (``domain/documents.PRIVATE_PARTS``) **und** das Schloss der Person
    (``staff_facts.lock``) – der unterschriebene Scan erbt es. Nur ein Dokument, das an nichts
    anderem hängt (``staff_facts.document_problem``)."""
    def handler(db: Session, actor: UserProfile, doc: Document, object_id: int,
                part: Optional[str], extra: dict[str, Any]) -> None:
        from . import staff_facts, timekeeping
        person = people.by_object_id(db, object_id)
        if person is None or not staff_facts.may_see(actor, person):
            raise NotFound("Diese Personalangaben gibt es nicht.")
        what = (part or "").removeprefix("staff:")
        fits = {"contract": what.isdigit(), "permit": what == "permit",
                "allowance": what.startswith("allowance-"), "notice": what == "notice",
                "uvg": what == "uvg", "reference": what == "reference"}[want]
        if not (part or "").startswith("staff:") or not fits:
            raise Invalid(f"«{part}» ist hier kein Teil der Anstellung.", field="part")
        if want != "permit":
            policy.require(actor, "pay.admin")
        if want == "contract" and not any(c.id == int(what) for c in
                                          timekeeping.load(db, person).contracts):
            raise NotFound(f"Den Vertrag «{what}» gibt es bei «{person.display_name}» nicht.")
        why = staff_facts.document_problem(db, doc, person)
        if why is not None:
            raise Invalid(why, field="document")
        staff_facts.lock(db, doc, person)
    return handler


def _registration(db: Session, actor: UserProfile, doc: Document, object_id: int,
                  part: Optional[str], extra: dict[str, Any]) -> None:
    """Die Anmeldung einer Absenz im Lohn (2b): EO-Anmeldung an ``staff:eo-<Id der Absenz>``,
    Unfallmeldung an ``staff:suva-<Id>`` – nur der Admin, Schloss der Person; damit ist die Aufgabe
    erledigt (``payroll_time.due``)."""
    from . import payroll_time, staff_facts
    person = people.by_object_id(db, object_id)
    if person is None or not staff_facts.may_see(actor, person):
        raise NotFound("Diese Personalangaben gibt es nicht.")
    policy.require(actor, "pay.admin")
    why = payroll_time.registration_problem(db, person, part)
    if why is not None:
        raise Invalid(why, field="part")
    staff_facts.lock(db, doc, person)


def _expense(db: Session, actor: UserProfile, doc: Document, object_id: int,
             part: Optional[str], extra: dict[str, Any]) -> None:
    """Eine Spesenquittung (2b) an ``pay:expense-<…>`` der Person – sie selbst oder der Admin;
    Schloss der Person. Gezahlt wird erst, wenn der Admin sie bestätigt
    (``payroll_time.confirm_expense``)."""
    import re
    from . import staff_facts
    person = people.by_object_id(db, object_id)
    if person is None or not staff_facts.may_see(actor, person):
        raise NotFound("Diese Personalangaben gibt es nicht.")
    if re.fullmatch(r"pay:expense-[0-9A-Za-z]{1,40}", part or "") is None:
        raise Invalid(f"«{part}» ist kein Teil einer Quittung (pay:expense-<…>).", field="part")
    why = staff_facts.document_problem(db, doc, person)
    if why is not None:
        raise Invalid(why, field="document")
    staff_facts.lock(db, doc, person)


def _tariff(db: Session, actor: UserProfile, doc: Document, object_id: int,
            part: Optional[str], extra: dict[str, Any]) -> None:
    """Die Quellensteuer-Tarifdatei eines Kantons und Jahres an einer eigenen Gesellschaft
    (``qst:SG-2027``, nur der Admin) – nur, was der Leser annimmt und zu Teil und Jahr passt."""
    import re
    from ..domain import qst_tariff
    from . import sites
    policy.require(actor, "pay.admin")
    sites.require_own(db, object_id)
    found = re.fullmatch(r"qst:([A-Z]{2})-(20[0-9]{2})", part or "")
    if found is None:
        raise Invalid(f"«{part}» ist kein Teil einer Tarifdatei (qst:SG-2027).", field="part")
    raw = documents.raw_of(db, doc)
    if not raw:
        raise Invalid("Die Tarifdatei ist leer.", field="document")
    tariff = qst_tariff.parse(raw)
    if (tariff.canton, tariff.year) != (found[1], int(found[2])):
        raise Invalid(f"Die Datei ist der Tarif {tariff.canton} {tariff.year}, nicht "
                      f"{found[1]} {found[2]}.", field="document")


#: Ein Handler prüft und löst aus; gibt er einen Teil zurück, steht die Referenz dort (der
#: Nachweis an der Wurzel seiner Absenz), sonst am gegebenen.
Handler = Callable[[Session, UserProfile, Document, int, Optional[str], dict[str, Any]],
                   Optional[str]]

#: ►►► **Was ein Pflichtfeld am Datensatz auslöst.** ◄◄◄ ``voucher.doc`` setzt nur das
#: Zahlungsmodul selbst (``voucher_docs``) – von aussen gibt es dafür keinen Weg.
HANDLERS: dict[str, Handler] = {
    "voucher.original": _original,
    "voucher.export": _export,
    "time.proof": _proof,
    "capture.photo": _photo,
    "company.agb": _company,
    "company.privacy": _company,
    "staff.contract": _staff("contract"),
    "staff.permit": _staff("permit"),
    "staff.allowance": _staff("allowance"),
    "staff.registration": _registration,
    "staff.notice": _staff("notice"),
    "staff.uvg": _staff("uvg"),
    "staff.reference": _staff("reference"),
    "pay.expense": _expense,
    "company.qst_tariff": _tariff,
}


def apply(db: Session, *, actor: UserProfile, doc: Document, object_id: int,
          part: Optional[str], field: str, extra: Optional[dict[str, Any]] = None) -> Document:
    """Ein Dokument in ein Pflichtfeld – prüfen, auslösen, Referenz setzen."""
    handler = HANDLERS.get(field)
    if handler is None:
        raise Invalid(f"Das Feld «{field}» setzt man hier nicht.")
    part = handler(db, actor, doc, object_id, part, extra or {}) or part
    return documents.set_field(db, document_object_id=doc.object_id, object_id=object_id,
                               part=part, field=field)
