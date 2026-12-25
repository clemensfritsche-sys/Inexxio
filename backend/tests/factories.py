"""**Personen und Firmen für Tests – an EINER Stelle**, mit Nummern aus dem echten Kreis.

Die Nummer kommt immer aus ``objects.next_object_id`` (Sequence + Registry), nie aus
``random``: eine erfundene Nummer steht in keiner Registry, und zwei Läufe können sie
doppelt ziehen. Als Fixture gebunden: ``make_person``, ``make_firm``, ``own_company``
(``tests/conftest.py``). Dazu das Haus (der Betreiber mit Anschrift, MWST-Nummer und
Rechtstexten) und ein freigegebenes Dokument.
"""

import uuid
from typing import Any, Optional


def new_person(db, role: str = "user", *, company: Optional[int] = None,
               email: Optional[str] = None, uid: Optional[str] = None,
               first_name: str = "Lea", last_name: Optional[str] = None, **extra: Any):
    """Eine Person mit Rolle (``policy.ROLES``), optional einer Firma zugeordnet."""
    from app.models import UserProfile
    from app.services.objects import next_object_id

    oid = next_object_id(db, "user")
    person = UserProfile(firebase_uid=uid or f"uid-{oid}", email=email or f"p{oid}@x.ch",
                         role=role, object_id=oid, first_name=first_name,
                         last_name=last_name if last_name is not None else f"M{oid}",
                         company_object_id=company, **extra)
    db.add(person)
    db.flush()
    return person


def new_firm(db, name: Optional[str] = None, form: str = "AG", *, own: bool = False,
             uid: Optional[str] = None, **extra: Any):
    """Eine Firma – fremd (Identität) oder eigene Gesellschaft (``own``); weitere Spalten
    (``country`` …) als Schlüsselwort."""
    from app.models import CompanySettings
    from app.services.objects import next_object_id

    if own:                                      # ohne IBAN geht keine Rechnung hinaus (``seller.assert_payable``)
        extra = {"iban": "CH9300762011623852957", **extra}
    oid = next_object_id(db, "organization")
    firm = CompanySettings(object_id=oid, company_name=name or f"Firma {oid}",
                           legal_form=form, is_own=own, uid_number=uid,
                           **{"email": "", **extra})
    db.add(firm)
    db.flush()
    return firm


def paid_slip(db, person: int, company: int, month, kind: str = "regular"):
    """►► **Eine Abrechnung, die in einer Zahlungsdatei steht** – ohne Lohnlauf, nur was die
    Zeiterfassung liest (``pay_slips.filed``): die Zeile ``wage_slips`` und das Ereignis
    ``pay.file``. Für Tests der Regel «abgeschlossen mit dem Lohn» (``timekeeping.paid_until``). ◄◄"""
    from app.models import WageSlip
    from app.services import log

    slip = WageSlip(person_object_id=person, company_object_id=company, month=month, kind=kind,
                    slip={}, checksum="test")
    db.add(slip)
    db.flush()
    log.event(db, "pay.file", company, {"month": f"{month:%Y-%m}", "n": 1,
                                        "msg_id": f"test-{slip.id}", "slips": [slip.id]})
    return slip


def messages_of(db, object_id: int) -> list:
    """Der Verlauf eines Datensatzes als Nachrichten, älteste zuerst (``communication.page``)."""
    from app.services import communication as comm
    found, sizes = comm.page(db, comm.scope(db, object_id), None, comm.PAGE, None)
    out = comm.load(db, [i for i, _ in found])
    for m in out:
        m.recipients = sizes.get(m.id, 0)
    return out


#: Das Postfach der Tests – eine (gedachte) eigene Gesellschaft.
TEST_CHANNEL = "c999999990"


def post_office(db, monkeypatch, channel: str = TEST_CHANNEL):
    """►►► **Das Test-Postfach**: verbunden, und was hinaus soll, ist sofort draussen. ◄◄◄
    Eine Mail kennt nur zwei Wege – sie geht hinaus, oder sie wartet auf ihr Postfach; hier
    geht sie hinaus, ohne Gmail (``mailbox.send_after`` vermerkt sie als gesendet)."""
    import uuid
    from app.models import Mailbox, Message
    from app.services import mail_place, mailbox
    box = mailbox.active(db, channel)
    if box is None:
        box = Mailbox(channel=channel, address=f"info+{channel}@example.ch",
                      owner_object_id=1, token="x")
        db.add(box)
        db.flush()

    def deliver(session) -> None:
        for m in session.query(Message).filter(Message.outgoing.is_(True)).all():
            m.outgoing = False
            mail_place.place(session, m.id, m.channel, f"g-{uuid.uuid4().hex[:12]}")
        session.flush()
    monkeypatch.setattr(mailbox, "send_after", deliver)
    return box


def by_gmail(db, gmail_id: str):
    """Die Nachricht zu einer Gmail-Nummer – gleich, in welchem Postfach sie liegt."""
    from app.models import Message, MessageCopy
    return db.query(Message).join(MessageCopy, MessageCopy.message_id == Message.id).filter(
        MessageCopy.gmail_id == gmail_id).one_or_none()


def place_of(db, msg):
    """Der erste Ort einer Nachricht (``MessageCopy``) – ``None``: sie liegt in keinem Postfach."""
    from app.services import mail_place
    return next(iter(mail_place.copies(db, [msg.id]).get(msg.id, [])), None)


def quiet_outbox(db) -> None:
    """Was andere Tests zum Versand gaben, gilt hier als draussen – ein Test, der zählt, was
    hinausgeht, sieht nur seine eigenen Mails (zurückgerollt mit dem Test)."""
    from app.models import Message
    db.query(Message).filter(Message.outgoing.is_(True)).update(
        {Message.outgoing: False}, synchronize_session=False)
    db.flush()


def house(db):
    """**Das Haus** – der Betreiber mit Anschrift, Rechtsform, Kontaktweg, MWST-Nummer, IBAN
    und Rechtstexten (wie nach dem Start)."""
    from app.models import CompanySettings
    from app.services import objects as obj, sites
    home = sites.find_operator(db)
    if home is None:
        home = CompanySettings(is_operator=True, is_own=True,
                               object_id=obj.next_object_id(db, "organization"))
        db.add(home)
    for field, value in (("company_name", "Inexxio"), ("legal_form", "AG"),
                         ("street", "Industriestrasse"), ("street_nr", "12"),
                         ("zip_code", "9430"), ("city", "St. Margrethen"), ("country", "CH"),
                         ("vat_number", "CHE-123.456.788 MWST"),
                         ("email", "rechnung@inexxio.test"), ("phone", "+41 71 744 00 00"),
                         ("iban", "CH9300762011623852957")):
        if not getattr(home, field):
            setattr(home, field, value)
    db.flush()
    legal_documents(db, home)
    return home


def legal_documents(db, company):
    """AGB und Datenschutz als Dokumente der Gesellschaft – aus der Vorlage, wie die
    Übernahme beim Start sie anlegt (``services/legal``)."""
    from app.services import documents, legal
    for kind, field in legal.FIELD_OF.items():
        if legal.document_of(db, company, kind) is None:
            found = legal.template(kind)
            doc = legal._file_template(db, company, kind, found, found[0], None)
            documents.set_field(db, document_object_id=doc.object_id,
                                object_id=company.object_id, part=None, field=field)


def document(db, raw=b"x", mime="image/webp", filename="r.webp", name="Test"):
    """Ein freigegebenes Dokument ohne Referenz."""
    from app.services import documents
    doc, _ = documents.file(db, raw=raw + uuid.uuid4().hex.encode(), filename=filename,
                            mime=mime, art="Rechnung", name=name, source="file", refs=[],
                            actor=None)
    return doc


def party(db, name: str = "Muster AG", *, form: str = "AG", role: str = "user",
          country: str = "CH", firm: bool = True, own: bool = False, unique: bool = True,
          first_name: Optional[str] = "Anna", last_name: Optional[str] = "Keller",
          street: str = "Feldstrasse 8", zip_code: str = "9450", city: Optional[str] = None):
    """Eine Person von aussen (mit fremder Firma, ohne oder als Teil des Hauses) und ihre
    Anschrift im Adressbuch. ``unique`` hängt dem Firmennamen ein Kürzel an (der Schlüssel aus
    Name + Rechtsform ist eindeutig)."""
    from app.services import address_book, sites
    company = None
    if own:
        company = sites.find_operator(db)
    elif firm:
        company = new_firm(db, f"{name} {uuid.uuid4().hex[:4]}" if unique else name, form,
                           country=country)
    user = new_person(db, role, first_name=first_name, last_name=last_name,
                      email=f"{uuid.uuid4().hex[:8]}@example.test",
                      company=company.object_id if company else None)
    user.last_name = last_name
    account = "business" if (company is not None and not own) else "private"
    city = city or ("Altstätten" if country == "CH" else "München")
    address_book.add(db, user, {"account": account, "street1": street, "zip": zip_code,
                                "city": city, "country": country})
    db.flush()
    return user


def send(db, doc, people, staff):
    """**Senden, wie die Eingabe an der Person** – je Empfänger eine Mail mit dem Dokument
    (``communication.create`` mit ``documents``, ``services/sending``)."""
    from app.domain import communication as dc
    from app.models import Mailbox
    from app.schemas.communication import MessageIn
    from app.services import communication, mailbox, sites
    channel = dc.company(sites.find_operator(db).object_id)
    if mailbox.usable(db, channel) is None:     # die Eingabe sendet nur über ein verbundenes Postfach
        db.add(Mailbox(channel=channel, address=f"info+{channel}@example.ch",
                       owner_object_id=staff.object_id, token="x"))
        db.flush()
    return [communication.create(db, MessageIn(channel=channel, to=[p.object_id],
                                               subject=doc.name or doc.art, body="Gerne.",
                                               documents=[doc.object_id]), staff)
            for p in people]


def fill_conformity(db, staff, piece, **data):
    """**Eine vollständige Mappe zur Konformität** (``services/conformity``) – selbst gebaut, hebt nichts, je Punkt ein Dokument."""
    from app.services import conformity
    conformity.set_case(db, staff, piece, {"kind": "built", "excluded": False})
    conformity.set_data(db, staff, piece, {"product": "Konsole", "description": "Trägt einen Schwenkarm an der Wand.", "year": 2027,
                                           "lifts": False, "fixed": False, "norms": ["EN ISO 12100:2010"], **data})
    for row in conformity.folder(db, piece).rows:
        conformity.set_point(db, staff, piece, row.point.key, {
            "documents": [document(db, mime="application/pdf", name=row.point.word).object_id], "note": "geprüft",
            "static_kg": "1000000", "dynamic_kg": "1000000", "capacity_kg": data.get("capacity_kg"), "ce": True})
