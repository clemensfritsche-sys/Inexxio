"""►►► **Der Schluss – rein** (Neubau E13; Zielbild Fassung 9 R15, R26, R27, R41–R48, R62; Tore T5, T6, T10). ◄◄◄

Ein Auftrag endet je Stück mit dem **Schluss** (``order_finishes``, append-only): gut oder gesperrt, und wohin es
geht. Hier steht, was die Regeln sagen – ohne Datenbank:

* **Wohin** (``targets``): ein gutes Stück dorthin, wo die Vorlage es will (``stock`` ins Lager · ``customer`` zum
  Kunden); ein gesperrtes bleibt (``stay``) oder geht – nur ein Stück des Kunden – zurück zu ihm (``back``, R41).
* **Tor T5 «gesperrt»** (R42): ein gesperrtes Stück geht nie als geliefert hinaus und steht nie auf einer Position.
* **Tor T6 «hinaus»** (R43): ein gutes Stück geht erst, wenn jeder Schritt erledigt (und geprüft) oder «nicht nötig»
  ist, kein Befund ohne Nachweis offen (R47), kein Vorschlag einer neueren Fassung wartet (R24) und – beim Kunden –
  die Papiere da sind, die Vorlage und Prüfpunkte verlangen (R48).
* **Tor T10 «fassung_scan»** (R26): ein Stück einer gesperrten Fassung geht nicht hinaus und wird nicht gegriffen
  oder verbaut – der Satz nennt ein freies Stück der gültigen Fassung und wo es liegt.
* **Position mit Stücken** (S3, R62): je Stück höchstens eine Position eines nicht stornierten Belegs; nur gut zum
  Kunden abgeschlossene Stücke dieses Auftrags; ein Muster (R27) nur mit Preis 0 und Grund «Muster»; zusammen nie
  mehr als die Menge der Position.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Optional

from . import gates
from . import steps as ds
from .errors import Conflict

#: Wohin – je ein Wort (generiert für die Oberfläche).
TARGETS = {"stock": "Ins Lager", "customer": "Zum Kunden", "stay": "Bleibt bei uns",
           "back": "Zurück zum Kunden"}


@dataclass(frozen=True)
class Done:
    """Ein gültiger Schluss eines Stücks (oder des Auftrags ohne Stück, ``piece = None``)."""

    id: int
    piece: Optional[int]
    outcome: str
    target: str
    day: Any
    by: Optional[int] = None


@dataclass(frozen=True)
class Row:
    """Eine Zeile aus ``order_finishes`` für die Ableitung."""

    id: int
    piece: Optional[int]
    outcome: str
    target: str
    day: Any
    undoes: Optional[int] = None
    by: Optional[int] = None


def live(rows: list[Row]) -> dict[Optional[int], Done]:
    """►► **Der gültige Schluss je Stück** – der jüngste, der nicht zurückgenommen ist. ◄◄"""
    gone = {r.undoes for r in rows if r.outcome == "undone"}
    out: dict[Optional[int], Done] = {}
    for r in sorted(rows, key=lambda r: r.id):
        if r.outcome not in ("undone", "returned") and r.id not in gone:
            out[r.piece] = Done(r.id, r.piece, r.outcome, r.target, r.day, r.by)
    return out


def return_problem(*, word: str, scrapped: bool, running: Optional[str], ours: bool, delivered: bool, rented: bool,
                   undo: Optional[str], on_open_line: Optional[str]) -> Optional[str]:
    """►► **Warum ein Stück nicht «zurückgenommen» wird** – oder ``None``. ◄◄ Zurück kommt nur, was wir verkauft und
    geliefert haben. Solange nichts verrechnet ist, genügt «Schluss zurücknehmen» am Auftrag (``undo`` = sein Auftrag)."""
    if scrapped:
        return f"Das Stück {word} ist verschrottet."
    if not ours:
        return f"Das Stück {word} gehörte immer dem Kunden – zurückgenommen wird nur, was wir verkauft haben."
    if not delivered:
        return f"Das Stück {word} ist nicht beim Kunden."
    if rented:
        return f"Das Stück {word} ist vermietet, nicht verkauft – «Umlagern» genügt."
    if running:
        return f"Das Stück {word} steckt im Auftrag {running} – zuerst dort loslassen."
    if on_open_line:
        return f"Das Stück {word} steht auf {on_open_line}, die noch nicht verrechnet ist – zuerst dort wegnehmen."
    if undo:
        return f"Das Stück {word} ist noch nicht verrechnet – am Auftrag {undo} genügt «Schluss zurücknehmen»."
    return None


def targets(blocked: bool, good: str, his: bool) -> list[str]:
    """►► **Wohin ein Stück am Schluss gehen kann** – gut: wohin die Vorlage will (``good``); gesperrt: bleibt, und
    was dem Kunden gehört (seine Herkunft, oder er kaufte es und hatte es schon), kann zu ihm zurück (R41). ◄◄"""
    if blocked:
        return ["stay", "back"] if his else ["stay"]
    return [good]


def target_problem(target: str, allowed: list[str]) -> Optional[str]:
    """Warum dieses Ziel nicht geht – oder ``None``."""
    if target in allowed:
        return None
    return f"Wohin? Hier geht nur {', '.join(f'«{TARGETS[t]}»' for t in allowed)}."


@gates.gate("T5", error=Conflict)
def blocked_problem(word: str, blocked: bool, inside: Optional[str] = None) -> Optional[str]:
    """►►► **Tor T5 «gesperrt»** (R42): ein gesperrtes Stück geht nie als geliefert hinaus und steht auf keiner
    Position. Dasselbe gilt mit einem gesperrten Teil darin (``inside`` = dessen Nummer). ``None``: nichts gesperrt. ◄◄◄"""
    if not blocked and inside:
        return gates.Problem(f"Im Stück {word} ist das gesperrte Stück {inside} – es geht nicht hinaus. Zuerst herausnehmen oder "
                             "dessen Sperre aufheben.", field="piece")
    if not blocked:
        return None
    return gates.Problem(f"Das Stück {word} ist gesperrt – es geht nicht als geliefert hinaus und steht auf keiner "
                         "Position.", field="piece")


_OPEN = {"next": "ist noch dran", "later": "ist noch nicht gemacht", "wait": "wartet",
         "check": "wartet auf die Prüfung durch jemand anderes", "confirm": "wartet auf die Bestätigung einer zweiten "
         "Person", "rework": "muss nachgearbeitet werden"}


def open_step(steps: list[dict[str, Any]], prog: ds.Progress, unit: Optional[int]) -> Optional[str]:
    """Der erste Schritt, der an dieser Einheit nicht durch ist – als Satz, oder ``None``."""
    for n in range(1, prog.steps + 1):
        state = prog.state.get((unit, n))
        if state in _OPEN:
            what = str(steps[n - 1].get("what") or f"Schritt {n}")
            return f"«{what}» {_OPEN[state]}."
    return None


def goes_away(steps: list[dict[str, Any]], prog: ds.Progress, unit: Optional[int]) -> bool:
    """Ist an dieser Einheit gerade ein Schritt «Auswärts» dran? Dann ist der Weg dorthin die Arbeit selbst."""
    n = next((n for n in range(1, prog.steps + 1) if prog.state.get((unit, n)) in _OPEN), None)
    return n is not None and prog.state[(unit, n)] in ("next", "rework") and steps[n - 1].get("where") == "away"


@gates.gate("T6", error=Conflict)
def out_problem(steps: list[dict[str, Any]], prog: ds.Progress, unit: Optional[int], *,
                proof: Optional[str] = None, proposal: bool = False,
                papers: Optional[str] = None) -> Optional[str]:
    """►►► **Tor T6 «hinaus»** (R43, R47, R48): nichts geht als gut hinaus, solange etwas offen ist – die erste offene
    Sache als Satz: ein Schritt (offen, wartet auf Prüfung oder Bestätigung, Nacharbeit), ein Befund ohne Nachweis
    (``proof``), ein Vorschlag einer neueren Fassung (``proposal``), ein Papier (``papers``). ``None``: es geht. ◄◄◄"""
    step = open_step(steps, prog, unit)
    if step:
        return gates.Problem(step, field="piece")
    if proof:
        return gates.Problem(proof, field="piece")
    if proposal:
        return gates.Problem("Eine neuere Fassung der Vorlage wartet auf den Entscheid – übernehmen oder die "
                             "bisherige behalten.", field="piece")
    if papers:
        return gates.Problem(papers, field="piece")
    return None


@gates.gate("T10", error=Conflict)
def version_problem(word: str, version_nr: str, blocked: bool, valid_nr: Optional[str],
                    free: Optional[tuple[str, str]]) -> Optional[str]:
    """►►► **Tor T10 «fassung_scan»** (R26): ein Stück einer gesperrten Fassung geht nicht hinaus, wird nicht
    gegriffen und nicht verbaut. Der Satz nennt die gültige Fassung und – gibt es eines – ein freies Stück davon mit
    seinem Halter (``free`` = (Stück, Halter)). Ein Stück des Kunden fragt das Tor nie (seine Reparatur ist
    erlaubt). ◄◄◄"""
    if not blocked:
        return None
    head = f"Dieses Stück ({word}) ist Fassung {version_nr} und gesperrt"
    if free is not None:
        return gates.Problem(f"{head} – nimm {free[0]} aus {free[1]} (Fassung {valid_nr}).", field="piece")
    if valid_nr:
        return gates.Problem(f"{head} – gültig ist {valid_nr}; ein freies Stück davon gibt es nicht.", field="piece")
    return gates.Problem(f"{head}.", field="piece")


# ─── Die Position mit Stücken (S3, R62, R27) ────────────────────────────────────────────────────────

def line_piece_problem(*, word: str, finished_here: bool, to_customer: bool, other_article: Optional[str] = None, blocked: bool, on_other: Optional[str],
                       sample: bool, line_price: Decimal, zero_reason: Optional[str], room: Decimal,
                       amount: Decimal) -> Optional[str]:
    """►► **Darf dieses Stück auf diese Position?** – der Satz, oder ``None``. ◄◄ Gut zum Kunden abgeschlossen in
    diesem Auftrag; nie gesperrt (T5); nicht schon auf einer anderen Position (``on_other`` = deren Beschreibung);
    ein Muster nur gratis mit Grund «Muster» (R27); die Menge reicht (``room`` = was die Position noch fasst,
    ``amount`` = was das Stück braucht)."""
    t5 = gates.check("T5", word, blocked)
    if t5:
        return t5
    if not finished_here or not to_customer:
        return f"Das Stück {word} ist in diesem Auftrag nicht zum Kunden abgeschlossen – zuerst «Abschliessen»."
    if on_other:
        return f"Das Stück {word} steht schon auf {on_other}."
    if other_article:
        return f"Verkauft ist {other_article} – das Stück {word} ist ein anderer Artikel."
    if sample and (line_price != 0 or zero_reason != "muster"):
        return f"Das Stück {word} ist ein Muster – es steht nur auf einer Position mit Preis 0 und Grund «Muster»."
    if amount > room:
        return f"Die Position fasst nur noch {room.normalize():f} – das Stück {word} braucht {amount.normalize():f}."
    return None


def counted(quantity: Decimal, unit: str) -> str:
    """Eine Menge mit ihrer Einheit: «18 Stk»."""
    return f"{quantity.normalize():f} {unit}".strip()


def short_problem(pos: int, quantity: Decimal, there: Decimal, unit: str, rest: bool = False) -> str:
    """►► **Tor T7: die Position zählt mehr, als gut geliefert ist** (18 von 20, 0 von 20) – mit den zwei Wegen hinaus. ◄◄
    ``rest``: neben der Position bleibt etwas zu verrechnen; dann fällt sie weg, statt dass der Auftrag storniert wird."""
    if there <= 0:
        return (f"Position {pos} zählt {counted(quantity, unit)}, gut geliefert ist nichts. Es fehlen {counted(quantity, unit)}: "
                f"nachliefern und zuordnen, oder {'an der Position «Nur Geliefertes verrechnen»' if rest else 'den Auftrag stornieren'}.")
    return (f"Position {pos} zählt {counted(quantity, unit)}, zugeordnet sind {counted(there, unit)}. Es fehlen "
            f"{counted(quantity - there, unit)}: nachliefern und zuordnen, oder an der Position «Nur Geliefertes verrechnen».")


def sample_hint(word: str) -> str:
    """►► **Der Satz vor der Offerte** – ein Muster im Auftrag und eine Ware mit Preis: am Schluss passt das nicht zusammen
    (R27, ``line_piece_problem``). Er nennt den Ausweg, solange noch nichts gebaut ist. ◄◄"""
    return (f"Das Stück {word} ist ein Muster und kann nicht verkauft werden. Soll der Kunde es bezahlen: am Artikel eine "
            "Fassung «Serie» freigeben und den Auftrag neu eröffnen.")


# ─── Die Garantie am Stück (E13, U41) ───────────────────────────────────────────────────────────────

def claim_problem(*, price: Decimal, zero_reason: Optional[str], word: str, delivered: bool,
                  covered_until: Optional[Any], day: Any) -> Optional[tuple[str, str]]:
    """►► **Ein Garantiefall** – eine Position mit Preis 0 und Grund «Garantie» nennt das Stück; die Garantie oder
    Gewährleistung läuft am Tag der Position noch (sonst «Kulanz»). (Feld, Satz) oder ``None``. ◄◄"""
    if price != 0 or zero_reason != "garantie":
        return "claim_piece", "Ein Garantiefall ist eine Position mit Preis 0 und Grund «Garantie»."
    if not delivered:
        return "claim_piece", f"Das Stück {word} ist nie zum Kunden abgeschlossen – ohne Lieferdatum keine Garantie."
    if covered_until is None or day > covered_until:
        return "zero_reason", (f"Garantie und Gewährleistung des Stücks {word} sind abgelaufen – das ist «Kulanz», "
                               "nicht «Garantie».")
    return None
