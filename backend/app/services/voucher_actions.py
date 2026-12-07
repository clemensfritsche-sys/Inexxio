"""►►► **Die Handlungen am Beleg** – jedes Verb EINMAL (``VERBS``), ``can`` als Auskunft
und Tor (``assert_allowed``), ``apply`` als die eine Tür. ◄◄◄

Die Verben selbst stehen in ``voucher_offer`` (bis zur Zusage) und ``voucher_billing`` (ab der
Zusage); was ein Verb an Stammdaten braucht, in ``voucher_rules`` (``NEEDS`` → ``gaps``); was
hereinkommt, liest ``voucher_input``.
"""

from dataclasses import dataclass
from typing import Any, Callable, Optional

from sqlalchemy.orm import Session


from ..core import clock
from ..core.config import payment_service_ready
from ..domain import voucher as vo
from ..models import (
    Order, ProcessStep,
    UserProfile, Voucher,
)
# Wer ohnehin alles sieht – Personal hat keine verengte Sicht (die eine Stelle).
from .voucher import (
    balance_of, changed_since_offer, deviation,
    expired, hold, inbound,
    is_billed, minus, next_reminder, of_step, parties_on,
    lapsed, quotes_of, units_problem, where_of,
)
from .voucher_head import (
    destination, follow, proof_missing,
)
from .voucher_money import (
    papers_due, refundable,
)
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain import policy
from .voucher_input import int_of
from . import voucher_billing as billing, voucher_offer as offer
from .voucher_billing import bill_problem, credit_problem, reversible
from .voucher_rules import NEEDS, gaps


# ---------------------------------------------------------------------------
# ►►► DIE VERBEN — EINE Deklaration je Verb ◄◄◄
# ---------------------------------------------------------------------------
#
# Die vier Fragen über ein Verb stehen in **einer Zeile** («eine Sache, eine Stelle»):
#
# ``stages``  in welchen Stufen ist es erlaubt?
# ``needs``   welche Stammdaten müssen dafür da sein? (kumulativ, siehe ``REQUIRED_FOR``)
# ``party``   darf die **Gegenpartei** es? – und zwar als Regel, nicht als Liste je
#             Richtung: «wer den Preis empfängt, nimmt an oder lehnt ab».
# ``run``     welche Funktion führt es aus? ``None`` = eigener Weg (``pay_online``
#             **löst** eine Zahlung aus und bucht nichts – gebucht wird, wenn der
#             Zahlungsdienst es meldet).

#: Wer die Gegenpartei sein darf – vier Regeln, keine Liste je Richtung.
NEVER = "never"
ALWAYS = "always"
#: Nur, wo **sie** den Preis nennt (Ausgabe): dann offeriert sie.
IF_THEY_PRICE = "they"
#: Nur, wo **wir** ihn nennen (Einnahme): dann nimmt sie an (eine Gegenofferte ist ein
#: neuer Beleg).
IF_WE_PRICE = "we"


@dataclass(frozen=True)
class Verb:
    """**Eine Handlung am Beleg** – alles über sie in einer Zeile."""

    stages: tuple[str, ...]
    run: Optional[Callable[..., None]] = None
    needs: tuple[str, ...] = ()
    party: str = NEVER
    #: Gibt es ein Papier hinaus? Die Karte zeigt es vorher (``voucher_docs.preview``) und fragt
    #: dort «Mail an Partei senden» · «Nur ablegen» (Nutzlast ``mail``, ``voucher_input.mail_of``).
    paper: bool = False
    #: **Was es tut** – ein Satz; daraus beschreibt sich ``VoucherUpdate.action`` (Mensch und KI).
    does: str = ""
    #: **Welche Felder der Nutzlast es liest** (``VoucherUpdate``); ein Papier-Verb dazu ``mail``
    #: (``inputs``).
    fields: tuple[str, ...] = ()

    @property
    def inputs(self) -> tuple[str, ...]:
        """Die Felder dieses Verbs – mit ``mail``, wo es ein Papier hinausgibt."""
        return self.fields + (("mail",) if self.paper else ())

    def allows(self, flow: vo.Direction) -> bool:
        """Darf die **Gegenpartei** dieses Verb – bei dieser Richtung?"""
        if self.party == ALWAYS:
            return True
        if self.party == IF_THEY_PRICE:
            return flow.quoted_by == vo.BY_PARTY
        if self.party == IF_WE_PRICE:
            return flow.quoted_by == vo.BY_US
        return False


def next_action(db: Session, row: Voucher) -> str:
    """**Welche Handlung steht an dieser Stufe an?** – die, deren Lücken zählen.

    Nur die Lücken, die gerade im Weg stehen – keine Mängelliste über alle Stufen. Liegt in der
    Anfrage schon ein Angebot mit Betrag, steht die **Zusage** an: ihre Lücken nennt der gesperrte
    Knopf (Befund B30 – vorher verschwand er ohne Grund).
    """
    if row.stage != vo.OFFER:
        return "bill"
    priced = any(q.amount is not None and q.state != vo.DECLINED for q in quotes_of(db, row))
    return "agree" if priced else "ask"


#: ►►► **Der eine Knopf der Leiste** – je Lage (``voucher_view.situation``, ihr Schlüssel) die
#: Verben in ihrer Vorrangfolge; es gilt das erste, das ``can`` führt. ◄◄◄ Keine Lage ohne
#: Zeile; eine leere Folge heisst: kein Knopf (die andere Seite ist dran, oder es ist zu Ende).
PRIMARY: dict[str, tuple[str, ...]] = {
    "draft": ("ask",), "expired": ("ask",), "changed": ("ask",), "declined": ("party",),
    "sent": (), "lapsed": (), "locked": ("revoke",),
    "agreed": ("bill",), "paper": ("release",),
    "deviation": ("accept",), "proof": ("export",), "done": (),
    "overpaid": ("refund",), "short": ("writeoff",), "open": ("pay",),
    "overdue": ("remind", "pay"), "cancelled": ("refund",),
}
#: Die Verben, deren Knopf auch dasteht, wenn ``can`` sie (noch) nicht führt – **gesperrt, mit
#: dem Grund** (fehlende Angaben, ``ask_problem``, ``bill_problem``): «noch nicht» statt «nie».
SHOWN_LOCKED = frozenset({"ask", "bill"})


def primary_of(key: str, allowed: Callable[[], list[str]]) -> Optional[str]:
    """**Welcher Knopf steht in der Leiste?** – das erste Verb der Lage, das ``can`` führt;
    sonst ihr erstes, wenn es gesperrt dastehen darf (``SHOWN_LOCKED``). ``allowed`` wird nur
    gefragt, wo die Lage überhaupt einen Knopf kennt."""
    order = PRIMARY[key]
    if not order:
        return None
    have = allowed()
    found = next((verb for verb in order if verb in have), None)
    if found is None and order[0] in SHOWN_LOCKED:
        return order[0]
    return found


def can(db: Session, row: Voucher, viewer: Optional[UserProfile]) -> list[str]:
    """►►► **Was darf DIESER Betrachter an DIESEM Beleg tun?** ◄◄◄

    Stufe **mal** Lage **mal** Rolle **mal** Vollständigkeit, an einer Stelle – dieselbe
    Antwort reist mit (``can`` im Embed) und weist in ``assert_allowed`` ab. **Auskunft und
    Tor**, nie zwei Massstäbe.
    """
    flow = vo.of(row.direction)
    out = [k for k, v in VERBS.items() if row.stage in v.stages]
    order, step = where_of(db, row)
    # ►►► **Passen die Stücke nicht mehr, bleibt nur «Stornieren»** – in jeder Stufe. ◄◄◄
    if order is not None and step is not None and units_problem(db, row, order, step):
        out = [a for a in out if a == "revoke"]
    # **Ein Beleg, der entfällt, hat nichts zu tun** (B48) – kein Knopf.
    if order is not None and step is not None and lapsed(db, row, order, step):
        return []
    money = balance_of(db, row)
    quotes = quotes_of(db, row)
    billed = is_billed(row)
    drop: set[str] = _offer_drops(db, row, flow, quotes) if row.stage == vo.OFFER else set()
    if not billed:
        drop |= {"pay", "pay_online", "writeoff", "tip", "remind", "export", "accept"}
    if deviation(db, row) is None:
        drop.add("accept")
    else:
        # **Bezahlt wird erst nach dem Entscheid über die Abweichung.**
        drop |= {"pay", "pay_online", "writeoff", "tip"}
    if not money.owed:
        drop |= {"pay", "pay_online", "writeoff"}
    if not money.overpaid:
        drop |= {"refund", "tip"}
    if not (flow.collects and not minus(row)):
        drop.add("tip")
    if row.stage == vo.CANCELLED:
        drop |= {"writeoff", "tip", "remind", "export"}
    nxt = next_reminder(db, row)
    if nxt is None or nxt[1] > clock.today():
        drop.add("remind")
    if not (billed and proof_missing(db, row)):
        drop.add("export")
    # **Eine Gutschrift nie über den Rest ihrer Rechnung** – dieselbe Regel wie ``bill``.
    if row.stage == vo.AGREED and (credit_problem(db, row) or bill_problem(db, row)):
        drop.add("bill")
    if not reversible(db, row):
        drop.add("reverse")
    if not papers_due(db, row):
        drop.add("release")
    # ►►► **Online bezahlen**: nur wo das Geld **zu uns** fliesst, mit eingerichtetem
    # Dienst und offenem Betrag. **Zurück auf die Karte** nur, wo eine Karten-Zahlung
    # dasteht, die man zurückgeben kann.
    if not (inbound(row) and payment_service_ready()):
        drop.add("pay_online")
    # **Wer schuldet zurück?** An einer Gutschrift ist ihr offener Betrag, was wir
    # erstatten; an einer Rechnung das Zuviel.
    owe_back = money.owed if minus(row) else money.overpaid
    if not (owe_back and payment_service_ready() and refundable(db, row)):
        drop.add("refund_online")
    # **Was Angaben braucht, die es nicht gibt, steht hier nicht – für jede Rolle.** Die
    # Lücken speisen ``can``; die Vollständigkeit ist damit keine zweite Regel.
    out = [a for a in out if a not in drop
           and not (VERBS[a].needs and gaps(db, row, action=a))]
    if not policy.inside(viewer):
        # Die Gegenpartei darf nur, was ihre Rolle im Beleg hergibt – und nur, solange sie
        # tatsächlich angefragt ist.
        if not any(q.party_id == viewer.object_id for q in quotes):
            return []
        return [a for a in out if VERBS[a].allows(flow)]
    return out


def _offer_drops(db: Session, row: Voucher, flow: vo.Direction, quotes: list) -> set[str]:
    """**Was vor der Zusage wegfällt** – ein Teil von ``can``."""
    drop: set[str] = set()
    if not quotes:
        drop |= {"revoke", "decline"}
    if not (quotes or parties_on(row)):
        drop.add("unask")
    # **Annehmen geht nur, solange die Offerte gilt** – und nur die aktuelle Fassung.
    if expired(db, row) or changed_since_offer(db, row) \
            or not any(q.state in (vo.QUOTED, vo.CHOSEN) for q in quotes):
        drop.add("agree")
    # **Einen fremden Preis erfasst nur, wo die Gegenpartei ihn nennt.**
    if flow.quoted_by == vo.BY_US or not quotes:
        drop.add("quote")
    # **Fremdwährung nur ins Ausland** – wo wir den Preis nennen.
    if flow.quoted_by == vo.BY_US and not vo.abroad(destination(db, row)[0]):
        drop.add("currency")
    return drop


def assert_allowed(db: Session, row: Voucher, action: str,
                   viewer: Optional[UserProfile],
                   party_id: Optional[int] = None) -> None:
    """►►► **Das Tor zu ``can`` – zwei Formen einer Regel, ein Namensstamm.** ◄◄◄

    Sie liest **dieselbe** Liste, auf dem gesperrten Beleg (``hold``). Nennt die Nutzlast
    die Partei (Zuschlag), gelten zusätzlich deren Lücken – ``can`` kennt sie noch nicht.
    Öffentlich, weil nicht jedes Verb durch ``apply`` läuft (Karte, Erstattung).
    """
    hold(db, row)
    needs = action in VERBS and bool(VERBS[action].needs)
    allowed = action in can(db, row, viewer)
    # **Zwei Gründe, zwei Handlungen**: eine fehlende Angabe (hingehen und eintragen) und
    # die Stufe bzw. der Zugang (siehe unten).
    missing = (gaps(db, row, action=action, party_id=party_id)
               if needs and (party_id is not None or not allowed) else [])
    if allowed and not missing:
        return
    if missing:
        first = missing[0]
        raise Invalid(f"Dafür fehlt {first['field_label']} bei «{first['record_label']}». "
                    f"{first['why']}"
                    + (f" (und {len(missing) - 1} weitere Angabe"
                       f"{'n' if len(missing) > 2 else ''})" if len(missing) > 1 else ""))
    flow = vo.of(row.direction)
    # **Der Satz nennt den richtigen Grund**: fehlt allein der Zugang (die Stufe stimmt),
    # sagt er das, nicht die Stufe.
    if (action in VERBS and not VERBS[action].allows(flow)
            and not policy.inside(viewer)):
        raise Conflict(f"«{action}» ist an diesem Beleg nicht Ihre Handlung – darüber "
                    f"entscheidet die andere Seite.")
    raise Conflict(f"«{action}» geht hier nicht: der Beleg steht auf "
                f"«{flow.label_of(row.stage)}».")


# ---------------------------------------------------------------------------
# ►► DIE HANDLUNGEN
# ---------------------------------------------------------------------------

def apply(db: Session, *, order: Order, step: ProcessStep, action: str,
          payload: dict[str, Any], actor: Optional[UserProfile] = None) -> Voucher:
    """**Eine Handlung am Beleg** – ein Endpunkt, eine Tabelle.

    Danach ziehen die Stücke weiter, sobald sie dürfen (``process.carry_on``) – mit der
    Zusage, bei Vorauszahlung mit dem Geld; eine Quittung steht danach an (``papers_due``).
    """
    row = of_step(db, step.id)
    if row is None:
        raise NotFound("Zu diesem Modul gibt es keinen Beleg.")
    if action not in VERBS:
        raise Invalid(f"«{action}» ist keine Handlung an einem Beleg.", field="action")
    # **Die Positionen stehen frisch, bevor geprüft und gehandelt wird** – und danach, falls
    # das Verb die Anschrift änderte (``voucher_head.follow``; das Lesen schreibt nie).
    follow(db, [order.id])
    # **Die Nutzlast weiss, um wen es geht** – beim Zuschlag steht die Gegenpartei dort,
    # und die Vollständigkeitsprüfung muss sie kennen, bevor ``agree`` sie setzt.
    assert_allowed(db, row, action, actor, int_of(payload.get("party")))
    run = VERBS[action].run
    if run is None:
        raise Conflict(f"«{action}» ändert den Beleg nicht – diese Handlung hat ihren "
                    f"eigenen Weg.")
    # **Mail oder nur ablegen** (B52) liest jedes Verb, das ein Papier ausgibt, aus der Nutzlast
    # (``voucher_input.mail_of``) – gewählt beim Freigeben, sonst per Mail.
    run(db, order=order, step=step, row=row, data=payload, actor=actor)
    db.flush()
    follow(db, [order.id])
    from . import process as process_svc
    process_svc.carry_on(db, order=order, step=None,
                         actor_id=actor.id if actor is not None else None)
    return row


#: Was jede Geld-Zeile trägt (``voucher_billing._entry``).
_MONEY = ("booked_on", "reference", "note")

#: ►►► **DIE EINE TABELLE.** ◄◄◄ Wer ein Verb hinzufügt, schreibt eine Zeile und hat damit
#: Stufe, Stammdaten, Zugang und Wirkung erklärt. Die Lage (abgelaufen, Stücke weg,
#: überzahlt …) prüft ``can`` – an derselben Stelle für Knopf und Tür.

VERBS: dict[str, Verb] = {
    # **Vor der Zusage** – hier wird der Beleg geschrieben. Die Währung gehört dem, der
    # den Preis nennt.
    "currency": Verb(stages=(vo.OFFER,), run=offer.currency, party=IF_THEY_PRICE,
                     does="die Währung setzen – eine je Vorgang", fields=("currency",)),
    "issuer": Verb(stages=(vo.OFFER,), run=offer.issuer,
                   does="die eigene Gesellschaft wählen, die den Beleg stellt", fields=("issuer",)),
    "incoterm": Verb(stages=(vo.OFFER,), run=offer.incoterm,
                     does="die Lieferbedingung (Incoterms 2020) setzen", fields=("incoterm",)),
    "terms": Verb(stages=(vo.OFFER,), run=offer.terms,
                  does="Liefer- und Zahlungsfrist, Gültigkeit der Offerte",
                  fields=("lead_days", "payment_days", "valid_days")),
    "price": Verb(stages=(vo.OFFER,), run=offer.price,
                  does="die Positionen bepreisen – gespeichert, nicht abgeschickt",
                  fields=("lines",)),
    "party": Verb(stages=(vo.OFFER,), run=offer.add_party,
                  does="die Gegenpartei wählen, wo das Modul niemanden nennt (nicht dasselbe wie ask)",
                  fields=("party",)),
    "address": Verb(stages=(vo.OFFER,), run=offer.address,
                    does="Rechnung an die Firma, Rechnungs- und Lieferadresse wählen",
                    fields=("bill_to_company", "billing_address", "delivery_address")),
    "ownership": Verb(stages=(vo.OFFER,), run=offer.ownership,
                      does="wem die Stücke danach gehören", fields=("ownership",)),
    "correct": Verb(stages=(vo.OFFER,), run=billing.correct,
                    does="sagen, welchen Beleg dieser mindert", fields=("corrects",)),
    "ask": Verb(stages=(vo.OFFER,), run=offer.ask, needs=NEEDS["ask"], paper=True,
                does="anfragen bzw. anbieten – leer heisst: alle zugelassenen",
                fields=("parties",)),
    "unask": Verb(stages=(vo.OFFER,), run=offer.unask,
                  does="eine Anfrage zurückziehen", fields=("party",)),
    "quote": Verb(stages=(vo.OFFER,), run=offer.quote, needs=NEEDS["quote"], party=IF_THEY_PRICE,
                  does="einen Preis an EINER Angebotszeile erfassen – auch von der Gegenpartei",
                  fields=("party", "amount", "lead_days", "payment_days", "reference")),
    "decline": Verb(stages=(vo.OFFER,), run=offer.decline, party=ALWAYS,
                    does="eine Angebotszeile absagen – auch von der Gegenpartei",
                    fields=("party",)),
    # **Die Zusage gibt kein Papier aus** – die Auftragsbestätigung steht danach an
    # (``papers_due``) und geht mit «release» hinaus.
    "agree": Verb(stages=(vo.OFFER,), run=offer.agree, needs=NEEDS["agree"],
                  party=IF_WE_PRICE, does="den Zuschlag geben",
                  fields=("party", "amount", "lead_days", "payment_days")),
    # **Stornieren** – ein Wort in jeder Stufe (vor der Zusage erst, wenn etwas
    # hinausging, ``can``).
    "revoke": Verb(stages=(vo.OFFER, vo.AGREED, vo.BILLED), run=billing.revoke, paper=True,
                   does="stornieren – nach der Rechnung entsteht die Gutschrift von selbst",
                   fields=("note",)),
    # **DIE Rechnung** – eine Schwelle von ``agreed`` nach ``billed``.
    "bill": Verb(stages=(vo.AGREED,), run=billing.bill, needs=NEEDS["bill"], paper=True,
                 does="die Rechnung stellen bzw. die Lieferantenrechnung erfassen – es gibt genau eine",
                 fields=("billed_on", "amount", "vat", "reference", "original", "party_uid")),
    "accept": Verb(stages=(vo.BILLED,), run=billing.accept,
                   does="eine abweichende Lieferantenrechnung so annehmen", fields=("note",)),
    # **Das Geld** – auch nach dem Storno muss es zurückgehen können.
    "pay": Verb(stages=(vo.BILLED,), run=billing.pay, does="eine Zahlung erfassen",
                fields=_MONEY + ("method", "amount", "iban")),
    "refund": Verb(stages=(vo.BILLED, vo.CANCELLED), run=billing.refund,
                   does="erstatten, was zu viel kam", fields=_MONEY + ("method", "amount", "iban")),
    "writeoff": Verb(stages=(vo.BILLED,), run=billing.writeoff, does="den Rest ausbuchen",
                     fields=_MONEY + ("reason",)),
    "tip": Verb(stages=(vo.BILLED,), run=billing.tip,
                does="zu viel Bezahltes als Trinkgeld behalten", fields=_MONEY),
    "reverse": Verb(stages=(vo.BILLED, vo.CANCELLED), run=billing.reverse,
                    does="eine falsch erfasste Geld-Zeile gegenbuchen", fields=("entry",)),
    "remind": Verb(stages=(vo.BILLED,), run=billing.remind, paper=True,
                   does="mahnen – die nächste Stufe"),
    "export": Verb(stages=(vo.BILLED,), run=billing.export,
                   does="den Ausfuhrnachweis erfassen (Nummer der Veranlagungsverfügung, Dokument)",
                   fields=("reference", "original")),
    # **Ein anstehendes Papier freigeben** (Auftragsbestätigung, Quittung – ``papers_due``).
    "release": Verb(stages=(vo.AGREED, vo.BILLED), run=billing.release, paper=True,
                    does="ein anstehendes Papier freigeben (Auftragsbestätigung, Quittung)",
                    fields=("kind",)),
    # ``run=None``: **sie ändern den Beleg nicht.** Gebucht wird erst, wenn der
    # Zahlungsdienst es meldet. Eigener Weg, **dieselbe Tür** (``assert_allowed``).
    "pay_online": Verb(stages=(vo.BILLED,), party=ALWAYS,
                       does="mit Karte bezahlen – eigene Route, nicht über diese"),
    "refund_online": Verb(stages=(vo.BILLED, vo.CANCELLED),
                          does="auf die Karte erstatten – eigene Route, nicht über diese"),
}

#: Die Verben, die ein Papier hinausgeben (``Verb.paper``) – die Karte zeigt sie mit dem
#: Papierflieger.
PAPER_VERBS = tuple(k for k, v in VERBS.items() if v.paper)


