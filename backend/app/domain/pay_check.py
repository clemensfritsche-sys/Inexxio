"""►►► **Tor T11 – eine Zahlungsdatei geht erst hinaus, wenn eine zweite Person sie freigibt** (R69, Bauplan E7). ◄◄◄

Rein: keine Datenbank. **Wer** die zweite Person ist, setzt der Admin an der Gesellschaft (Inhaber 21.12.2026,
``services/pay_journal.set_checker``); ist niemand gesetzt, ist das Tor offen – die Datei entsteht allein, wie vor
E7. Ist jemand gesetzt, **nie allein**: die Freigabe ist ihre Unterschrift unter dem Papier «Zahlungsauftrag»
(``services/pay_journal.make_order``), und der Auftrag gilt nur für genau die Auszahlungen, die er zeigt.

Der Stand eines Auftrags (``Order``) kommt aus dem Dienst; hier steht nur, was er für die Datei heisst.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, Optional

from . import iban as ib
from .errors import Conflict
from .gates import gate


@dataclass(frozen=True)
class Order:
    """Der jüngste Zahlungsauftrag eines Monats, wie ihn die Datei sieht."""

    #: Keiner (none) · wartet auf die Unterschrift (waiting) · signed · declined · changed (andere
    #: Auszahlungen als die, die er zeigt: eine andere Abrechnung, ein anderer Name, ein anderes Konto – auch das der
    #: Gesellschaft –, ein anderer Betrag).
    state: str
    number: Optional[int] = None


def payouts(rows: Iterable[tuple[str, str, Decimal]], debtor: str) -> str:
    """►►► **Die Prüfsumme der Auszahlungen** – je Zahlung Name, Konto (IBAN) und Betrag, in jeder Reihenfolge gleich, dazu das Konto
    der Gesellschaft (``debtor``), von dem sie gehen. ◄◄◄ Sie steht am Auftrag; stimmt sie bei der Datei nicht mehr, hat die zweite
    Person etwas anderes unterschrieben (ein getauschtes Konto). Der Tag der Ausführung zählt nicht: er rückt mit dem Tag der Datei."""
    lines = sorted([name.strip(), ib.compact(iban), f"{amount:.2f}"] for name, iban, amount in rows)
    return hashlib.sha256(json.dumps([ib.compact(debtor), lines], ensure_ascii=False).encode()).hexdigest()


@gate("T11", error=Conflict)
def second_problem(checker: Optional[str], maker_is_checker: bool, order: Order) -> Optional[str]:
    """►► **Warum die Zahlungsdatei noch nicht entsteht** – oder ``None``. ◄◄ ``checker`` ist der Name der
    zweiten Person (``None``: niemand gesetzt, das Tor ist offen); ``maker_is_checker``: wer die Datei macht, IST die
    zweite Person – dann gäbe es keine zweite."""
    if checker is None:
        return None
    if maker_is_checker:
        return (f"«{checker}» ist als zweite Person für Zahlungsdateien gesetzt – die Datei macht darum jemand "
                f"anderes, sonst prüft niemand ein zweites Mal.")
    nr = f" {order.number}" if order.number else ""
    if order.state == "none":
        return f"Zuerst den Zahlungsauftrag erstellen – «{checker}» gibt ihn mit der Unterschrift frei."
    if order.state == "waiting":
        return f"Der Zahlungsauftrag{nr} wartet auf die Unterschrift von «{checker}»."
    if order.state == "declined":
        return f"«{checker}» hat den Zahlungsauftrag{nr} abgelehnt – für eine Datei braucht es einen neuen Auftrag."
    if order.state == "changed":
        return (f"Seit dem Zahlungsauftrag{nr} hat sich geändert, was ausbezahlt wird oder von welchem Konto – für "
                f"eine Datei braucht es einen neuen Auftrag.")
    return None
