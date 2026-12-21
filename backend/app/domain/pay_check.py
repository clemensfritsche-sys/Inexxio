"""►►► **Tor T11 – eine Zahlungsdatei geht erst hinaus, wenn eine zweite Person sie freigibt** (R69, Bauplan E7). ◄◄◄

Rein: keine Datenbank. **Wer** die zweite Person ist, setzt der Admin an der Gesellschaft (Inhaber 21.12.2026,
``services/pay_journal.set_checker``); ist niemand gesetzt, ist das Tor offen – die Datei entsteht allein, wie vor
E7. Ist jemand gesetzt, **nie allein**: die Freigabe ist ihre Unterschrift unter dem Papier «Zahlungsauftrag»
(``services/pay_journal.make_order``), und der Auftrag gilt nur für genau die Auszahlungen, die er zeigt.

Der Stand eines Auftrags (``Order``) kommt aus dem Dienst; hier steht nur, was er für die Datei heisst.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .errors import Conflict
from .gates import gate

#: Die Stände eines Zahlungsauftrags: keiner · wartet auf die Unterschrift · unterschrieben · abgelehnt ·
#: seither anders (andere Auszahlungen als die, die er zeigt).
ORDER_STATES = ("none", "waiting", "signed", "declined", "changed")


@dataclass(frozen=True)
class Order:
    """Der jüngste Zahlungsauftrag eines Monats, wie ihn die Datei sieht."""

    state: str
    number: Optional[int] = None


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
        return (f"Seit dem Zahlungsauftrag{nr} hat sich geändert, was ausbezahlt wird – für eine Datei braucht es "
                f"einen neuen Auftrag.")
    return None
