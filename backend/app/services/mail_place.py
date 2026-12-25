"""►►► **Wessen Mail ist das?** – EINE Regel, gerechnet aus dem Kopf der Mail (U86). ◄◄◄

* **Das Haus ist beteiligt** (info@ als Absender, im An, Cc oder als Postfach): alle sehen sie.
* **Nur persönliche Adressen**: nur diese Personen (``messages.personal``) – auch kein weiterer Admin.

Eine Mail in zwei Postfächern ist EINE Nachricht an zwei Orten (``MessageCopy``). In welcher Reihenfolge sie abgeholt
wird, ändert nichts: was der Kopf nicht sagt (eine Blindkopie), holt ``also_here`` nach – kommt das Haus dazu, sehen
sie alle; kommt eine weitere Person dazu, sieht auch sie sie. Zurück geht es nie.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from email.utils import getaddresses
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import report
from ..domain import communication as dc
from ..domain import policy
from ..models import Mailbox, MailSender, Message, MessageCopy, UserProfile
from .people import by_email, ensure, normalize_email

#: Eine Mail an mehr Empfänger legt keine Personen an – verknüpft werden die, die es schon gibt.
MANY = 20
#: Adressen dieser Anbieter gehören allen – ihre Domain ist nie «unsere».
PUBLIC = frozenset({"gmail.com", "googlemail.com"})


# ─── Welche Adressen sind «wir»? ───────────────────────────────────────────────────────

@dataclass(frozen=True)
class Own:
    """**Unsere Adressen**: die der Gesellschaften, die der Personen mit eigenem Postfach, und unsere Domains."""

    house: dict[str, Optional[int]]
    people: dict[str, int]
    domains: frozenset[str] = frozenset()

    def channel_of(self, addr: str) -> Optional[str]:
        """Das Postfach hinter einer Adresse (auch mit Zusatz: «lea+shop@…») – ``None``: nicht unsere."""
        for a in (addr, _plain(addr)):
            if a in self.house:
                return dc.company(self.house[a] or 0)
            if a in self.people:
                return dc.person(self.people[a])
        return None

    def alias(self, db: Session, addr: str) -> bool:
        """Eine Adresse unserer Domain, die zu niemandem gehört – ein Alias des Postfachs, in dem die Mail liegt."""
        return addr.rpartition("@")[2] in self.domains and by_email(db, addr) is None


def _plain(addr: str) -> str:
    local, _, domain = addr.rpartition("@")
    return f"{local.split('+')[0]}@{domain}"


def own(db: Session, companies: dict[str, int]) -> Own:
    """Die eigenen Adressen – jede, die je ein Postfach war (eine alte Mail bleibt unsere); das verbundene gilt vor dem
    früheren, die Kontakt-E-Mail einer Gesellschaft vor allem. Die Adresse einer Person im ERP ist nie das Haus, nur weil
    sie einmal so verbunden war."""
    house: dict[str, Optional[int]] = {}
    people: dict[str, int] = {}
    staff = {normalize_email(e) for (e,) in db.query(UserProfile.email).filter(
        UserProfile.role.in_(policy.STAFF_ROLES), UserProfile.email.isnot(None))}
    for mb in db.query(Mailbox).order_by(Mailbox.is_active, Mailbox.id):
        who = dc.person_of(mb.channel)
        if who is not None:
            house.pop(mb.address, None)
            people[mb.address] = who
        elif mb.is_active or mb.address not in staff:
            people.pop(mb.address, None)
            house[mb.address] = dc.company_of(mb.channel)
    for address, company in companies.items():
        people.pop(address, None)
        house[address] = company
    return Own(house, people, frozenset(a.rpartition("@")[2] for a in house) - PUBLIC)


# ─── An wen ging sie? ──────────────────────────────────────────────────────────────────

@dataclass
class Addressed:
    """Was der Kopf sagt: die Beteiligten je Rolle, ob das Haus dabei ist und ob es im «An» steht."""

    roles: dict[str, list[int]] = field(default_factory=lambda: {"to": [], "cc": [], "bcc": [], "about": []})
    #: Das Postfach des Hauses, das beteiligt ist – ``None``: keines, die Mail ist persönlich.
    house: Optional[str] = None
    to_house: bool = False
    #: Personen von uns, die sie bekamen oder schrieben.
    ours: set[int] = field(default_factory=set)
    #: Im «An» steht jemand von aussen.
    to_outside: bool = False

    @property
    def personal(self) -> Optional[list[int]]:
        return None if self.house else sorted(self.ours)


def addressed(db: Session, box: str, head: dict[str, str], ours: Own, *, sent: bool) -> Addressed:
    """Wer beteiligt ist – ``box`` ist das Postfach, in dem sie liegt. Eine unbekannte Adresse von aussen wird Person,
    ausser es sind mehr als ``MANY``. Eine Blindkopie nennt der Kopf nur an der eigenen, gesendeten Mail."""
    out = Addressed(house=box if dc.company_of(box) is not None else None)
    me = dc.person_of(box)
    if me is not None:
        out.ours.add(me)
    outside: list[tuple[str, str, str]] = []
    listed = False
    for role in ("to", "cc", "bcc") if sent else ("to", "cc"):
        for name, raw in getaddresses([head.get(role, "")]):
            addr = normalize_email(raw)
            if not addr or "@" not in addr:
                continue
            listed = True
            found = ours.channel_of(addr) or (box if ours.alias(db, addr) else None)
            if found is None:
                outside.append((role, addr, name))
            else:
                _add_own(out, role, found)
    if not listed and not sent:             # «undisclosed recipients»: sie meint das Postfach, in dem sie liegt
        _add_own(out, "to", box)
    _add_outside(db, out, outside)
    return out


def _add_own(out: Addressed, role: str, channel: str) -> None:
    person = dc.person_of(channel)
    if person is None:
        out.house = out.house or channel
        out.to_house = out.to_house or role == "to"
        return
    out.ours.add(person)
    if person not in out.roles[role]:
        out.roles[role].append(person)


def _add_outside(db: Session, out: Addressed, found: list[tuple[str, str, str]]) -> None:
    out.to_outside = any(role == "to" for role, _, _ in found)
    count = len({a for _, a, _ in found})
    for role, addr, name in found:
        person = ensure(db, addr, name) if count <= MANY else by_email(db, addr)
        if person is None or not person.object_id:
            continue
        out.roles[role].append(person.object_id)
        if policy.is_staff(person):             # eine Kollegin unter ihrer privaten Adresse hat sie auch bekommen
            out.ours.add(person.object_id)
    if count > MANY:
        report.info(f"MAILBOX mail to {count} addresses: only known people linked")


# ─── Wo sie liegt ──────────────────────────────────────────────────────────────────────

def place(db: Session, message_id: int, channel: str, gmail_id: Optional[str], thread_id: Optional[str] = None) -> None:
    """**Der Ort einer Nachricht in einem Postfach** – einmal je Postfach und Gmail-Nummer; derselbe Ort an einer
    anderen Nachricht zieht um (eine Mail, die wieder ins ERP geholt wird)."""
    if not gmail_id:
        return
    row = db.query(MessageCopy).filter(MessageCopy.channel == channel, MessageCopy.gmail_id == gmail_id).first()
    if row is None:
        db.add(MessageCopy(message_id=message_id, channel=channel, gmail_id=gmail_id, thread_id=thread_id))
    else:
        row.message_id, row.thread_id = message_id, thread_id or row.thread_id
    db.flush()


def copies(db: Session, ids: Iterable[int]) -> dict[int, list[MessageCopy]]:
    out: dict[int, list[MessageCopy]] = {}
    for c in db.query(MessageCopy).filter(MessageCopy.message_id.in_(list(ids))).order_by(MessageCopy.id):
        out.setdefault(c.message_id, []).append(c)
    return out


def at(db: Session, channel: str, gmail_id: Optional[str]) -> Optional[Message]:
    """Die Nachricht, die in diesem Postfach unter dieser Nummer liegt."""
    return db.query(Message).join(MessageCopy, MessageCopy.message_id == Message.id).filter(
        MessageCopy.channel == channel, MessageCopy.gmail_id == gmail_id).first() if gmail_id else None


def also_here(db: Session, msg: Message, box: str, raw: dict[str, Any], who: Addressed) -> None:
    """►► **Dieselbe Mail liegt auch in diesem Postfach.** ◄◄ Kommt damit das Haus dazu, sehen sie alle; kommt eine Person
    dazu, sieht auch sie sie – nur die Person DIESES Postfachs: wer sie aus dem ERP nahm, bekommt sie nicht durch das
    Postfach einer anderen zurück. Was schon alle sehen (auch, weil es jemand geöffnet hat), bleibt offen."""
    from .communication import inherit
    place(db, msg.id, box, raw.get("id"), raw.get("threadId"))
    if msg.personal is None or fresh(db, msg).personal is None:
        return
    if who.house is not None:
        msg.personal, msg.channel, msg.to_house = None, who.house, who.to_house
        db.flush()
        inherit(db, msg)
    else:
        msg.personal = sorted({*msg.personal, dc.person_of(box)} - {None})
    db.flush()


def fresh(db: Session, msg: Message) -> Message:
    """**Bevor ``personal`` sich ändert**: die Zeile gesperrt und neu gelesen – sonst machte ein zweiter Lauf mit seiner
    alten Liste wieder zu, was gerade für alle geöffnet wurde."""
    db.flush()
    db.refresh(msg, with_for_update=True)
    return msg


def unwilling(db: Session, address: str, people: Iterable[int]) -> set[int]:
    """Wer von diesen für diesen Absender «Nie ins ERP» gesagt hat – auch das Postfach einer Kollegin bringt sie nicht."""
    rows = db.query(MailSender.channel).filter(MailSender.address == address, MailSender.keep.is_(False),
                                               MailSender.channel.in_([dc.person(p) for p in people]))
    return {p for (c,) in rows if (p := dc.person_of(c)) is not None}


# ─── Über einen Absender entschieden ───────────────────────────────────────────────────

def decision(db: Session, channel: str, address: str) -> Optional[bool]:
    """``True`` = immer ins ERP, ``False`` = nie, ``None`` = es gilt die Regel des Filters."""
    row = db.query(MailSender.keep).filter(MailSender.channel == channel, MailSender.address == address).first()
    return row[0] if row else None


def decide(db: Session, channel: str, address: str, keep: Optional[bool], who: UserProfile) -> None:
    """«Künftig immer ins ERP» · «Nie ins ERP» · ``None``: wieder die Regel."""
    row = db.query(MailSender).filter(MailSender.channel == channel, MailSender.address == address).first()
    if keep is None:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(MailSender(channel=channel, address=address, keep=keep, decided_by=who.object_id))
    else:
        row.keep, row.decided_by = keep, who.object_id
    db.flush()
