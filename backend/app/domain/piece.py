"""►►► **Das Stück – rein** (Neubau E9; Zielbild Fassung 9 R6–R8, R12–R15, R17, R18; Tor T12). ◄◄◄

Ein Stück ist ein Ding mit eigener Nummer (R2). Gespeichert sind nur Tatsachen – wie es entstand, jeder Ort, jede
Sperre, jeder Auftrag –, alles andere ist hier abgeleitet, an EINER Stelle:

* **Zustand** (``state``): verschrottet · gesperrt (die zwei gespeicherten, R6) · im Auftrag · sonst wo es ist.
* **Ort** (R13): der Zeiger auf genau einen Halter – ein anderes Stück (Lagerfach, Gestell, Maschine), eine Person
  oder eine Firma. Die **Kette** geht von Halter zu Halter bis zu einer Person oder Firma (``chain``); ein Zyklus ist
  unmöglich (``move_problem``).
* **Wo es ist** (``where``): *bei uns* nur, wenn die Kette über Lagerplätze (Stücke eines Betriebsmittels) bei einer
  unserer Gesellschaften endet; über ein anderes Stück heisst es *verbaut*; sonst *bei einer Person* oder *beim
  Kunden*.
* **Eigentum** (R15): zuerst der jüngste nicht stornierte Beleg mit dem Stück auf einer Position (E13: ``party`` →
  es gehört der Partei, ``us`` → uns) oder, wenn jünger, sein Ausbau (E14: es folgt dem Gerät), sonst die Herkunft – vom Kunden bleibt es seins, sonst gehört es uns. Der
  Schluss allein setzt nie Eigentum.
* **«Frei bei uns»** (R14) – die EINE Lesestelle für Bestand: uns gehörig, bei uns, nicht gesperrt, in keinem
  laufenden Auftrag – und kein Betriebsmittel (R18). Ein Mietgerät beim Kunden ist nie Bestand, auch wenn sein Zustand
  sonst gleich aussähe.

Rein: keine Datenbank.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional, Sequence

from . import gates, words
from .errors import Conflict, Invalid

#: ►► Woher ein Stück kommt – generiert für die Oberfläche (``dump_vocab``). ◄◄
ORIGINS = {"supplier": "Vom Lieferanten", "customer": "Vom Kunden", "found": "Gefunden"}
#: ►► Abgeteilt (E13, Verkauf ab Lager): ein Teil des Inhalts eines anderen Stücks (``parent_id``). ◄◄
SPLIT = "split"
#: ►► Im Auftrag entstanden (E10a, Start «Neue Stücke») – kein Eingang, darum nicht unter ``ORIGINS``. ◄◄
MADE = "made"
#: ►► Ausgebaut (E14, Start «Aus einem Stück»): kam aus einem Gerät; wem es gehört, folgt dem Gerät (R16). ◄◄
REMOVED = "removed"
#: Jede Herkunft mit ihrem Wort – zum Zeigen.
ORIGIN_WORDS = {**ORIGINS, MADE: "Im Auftrag entstanden", SPLIT: "Abgeteilt", REMOVED: "Ausgebaut"}
#: So lang darf die Bezeichnung eines Stücks sein.
DESIGNATION_MAX = 120
#: Der abgeleitete Zustand eines Stücks.
STATES = {"free": "frei bei uns", "scrapped": "verschrottet", "blocked": "gesperrt", "in_order": "im Auftrag",
          "built_in": "verbaut", "person": "bei einer Person", "customer": "beim Kunden",
          "rented": "vermietet",
          "elsewhere": "bei uns, nicht frei", "used": "aufgebraucht", "void": "gab es nie"}
#: Die Marken (gespeichert, R6): gesperrt · aufgehoben · verschrottet · gab es nie (zu viel angelegt, nie begonnen) ·
#: zurückgenommen (das Verschrotten oder «gab es nie» davor gilt nicht).
MARKS = {"blocked": "Gesperrt", "released": "Sperre aufgehoben", "scrapped": "Verschrottet", "void": "Gab es nie",
         "restored": "Zurückgenommen"}
#: Weg ist weg: an einem solchen Stück geschieht nichts mehr – ausser, dass man es zurücknimmt.
GONE = ("scrapped", "void")
#: Tor T12: ab diesem Wert in CHF verschrottet nur, wer eine zweite Person hat (oder wenn der Preis fehlt).
LOSS_LIMIT = Decimal("500")


@dataclass(frozen=True)
class Holder:
    """Ein Glied der Kette: wer hält. ``kind``: ``piece`` · ``user`` · ``organization``."""

    object_id: int
    kind: str
    own: bool = False          # eine unserer Gesellschaften
    place: bool = False        # ein Stück eines Betriebsmittels (Lagerfach, Gestell …)
    staff: bool = False        # eine Person unseres Personals (sonst ist eine Person ein Kunde oder Lieferant)


@dataclass(frozen=True)
class Facts:
    """Was die Ableitung über ein Stück braucht."""

    origin: str
    asset: bool                # der Artikel ist ein Betriebsmittel (R18)
    mark: Optional[str]        # die Marke, die gilt: blocked · released · scrapped · void · None
    in_order: bool             # in einem laufenden Auftrag (R8)
    chain: tuple[Holder, ...]  # vom direkten Halter bis zur Person oder Firma
    used: bool = False         # E12: Material, dessen Rest 0 ist (Inhalt − Σ entnommen, R11)
    sold: Optional[str] = None  # E13: die Eigentumswahl des jüngsten Belegs mit dem Stück (party · us)
    rented: bool = False       # E15: unser Betriebsmittel, geliefert unter einem Mietvertrag


def owned_by_us(origin: str, sold: Optional[str] = None) -> bool:
    """►► **R15 – wem das Stück gehört** – zuerst der Beleg mit dem Stück (``sold``: ``party`` → der Partei, ``us``
    → uns), sonst die Herkunft: vom Kunden bleibt es seins. ◄◄"""
    if sold == "party":
        return False
    if sold == "us":
        return True
    return origin != "customer"


def where(chain: tuple[Holder, ...]) -> str:
    """►► **Wo ein Stück ist** – aus der Kette. ◄◄ ``free`` heisst hier nur «bei uns am Lagerplatz»."""
    if not chain:
        return "elsewhere"
    for h in chain[:-1]:
        if h.kind == "piece" and not h.place:
            return "built_in"
    if outside(chain):
        return "customer"
    return "person" if chain[-1].kind == "user" else "free"


def outside(chain: tuple[Holder, ...]) -> bool:
    """Endet die Kette bei jemand anderem – weder unsere Gesellschaft noch eine Person unseres Personals?"""
    return bool(chain) and not (chain[-1].own or chain[-1].staff)


def state(f: Facts) -> str:
    """►►► **Der Zustand eines Stücks** – EINE Ableitung (R6: nur gesperrt und verschrottet sind gespeichert). ◄◄◄"""
    if f.mark in GONE:
        return str(f.mark)
    if f.used:
        return "used"
    if f.mark == "blocked":
        return "blocked"
    if f.in_order:
        return "in_order"
    at = where(f.chain)
    if at == "free" and (f.asset or not owned_by_us(f.origin, f.sold)):
        return "elsewhere"
    return "rented" if at == "customer" and f.rented else at


def free_at_us(f: Facts) -> bool:
    """►►► **«Frei bei uns» – die EINE Lesestelle für Bestand** (R14, R18). ◄◄◄ Uns gehörig, die Kette endet über
    Lagerplätze bei uns, nicht gesperrt, in keinem laufenden Auftrag, kein Betriebsmittel."""
    return state(f) == "free"


def move_problem(piece_object_id: int, target: Holder, target_chain: tuple[Holder, ...]) -> Optional[str]:
    """►► **Warum ein Stück nicht dorthin kann** – oder ``None``. ◄◄ Ein Stück hält sich nie selbst, auch nicht über
    andere (R13: ohne Zyklus)."""
    if target.object_id == piece_object_id or any(h.object_id == piece_object_id for h in target_chain):
        return f"Das Stück {piece_object_id} kann nicht in sich selbst liegen – {target.object_id} liegt schon darin."
    return None


def assert_move(piece_object_id: int, target: Holder, target_chain: tuple[Holder, ...]) -> None:
    why = move_problem(piece_object_id, target, target_chain)
    if why is not None:
        raise Conflict(why, field="holder")


def leave_problem(open_: Optional[str], reason: Optional[str]) -> Optional[str]:
    """►► **Umlagern zum Kunden, obwohl im Auftrag etwas offen ist** (Punkt 9) – ``open_``: was; dann gehört ein Satz
    dazu. ◄◄ Eine Spur mit Namen, kein Verbot."""
    if open_ is None or reason:
        return None
    return f"Das geht hinaus, obwohl: {open_.rstrip('.')}. Warum? Ein Satz genügt."


def assert_leave(open_: Optional[str], reason: Optional[str]) -> None:
    why = leave_problem(open_, reason)
    if why is not None:
        raise Invalid(why, field="reason")


def mark_problem(current: Optional[str], kind: str) -> Optional[str]:
    """Warum diese Marke jetzt nicht geht – an einem verschrotteten nur «zurückgenommen» (R7), aufheben nur eine Sperre."""
    if kind == "restored":
        return None if current in GONE else "Das Stück ist nicht verschrottet – zurückzunehmen gibt es nichts."
    if current in GONE:
        return gone_text(current)
    if kind == "blocked" and current == "blocked":
        return "Das Stück ist schon gesperrt."
    if kind == "released" and current != "blocked":
        return "Das Stück ist nicht gesperrt."
    return None


def gone_text(mark: Optional[str]) -> str:
    """Der Satz an einem Stück, an dem nichts mehr geschieht."""
    word = "gab es nie" if mark == "void" else "ist verschrottet"
    return f"Das Stück {word} – an ihm geschieht nichts mehr. War es ein Versehen, lässt es sich am Stück zurücknehmen."


def restore_problem(mark: Optional[str], by_actor: bool, second: bool, checker: Optional[str],
                    actor_is_checker: bool) -> Optional[str]:
    """►►► **Warum diese Person ein Verschrotten (oder «gab es nie») nicht zurücknimmt** – oder ``None``. ◄◄◄ Ein Vertipper
    ist mit Grund zurückgenommen; ging das Verschrotten nur zu zweit (``second``: der unterschriebene Auftrag, T12), braucht
    auch das Zurücknehmen die zweite Person der Gesellschaft (``checker``) – nie, wer verschrottet hat (``by_actor``)."""
    if mark not in GONE:
        return "Das Stück ist nicht verschrottet – zurückzunehmen gibt es nichts."
    if not second or not by_actor and (checker is None or actor_is_checker):
        return None
    who = f"«{checker}»" if checker else "eine andere Person"
    return f"Dieses Stück wurde zu zweit verschrottet. Zurücknehmen kann es darum nur {who}."


def assert_restore(why: Optional[str]) -> None:
    """Zweite Form: weist mit dem Satz von ``restore_problem`` ab."""
    if why is not None:
        raise Conflict(why, code="restore")


def let_go_problem(begun: bool, made: bool, removed: bool, reason: Optional[str], *,
                   undone: bool = False) -> Optional[tuple[str, str]]:
    """►►► **Warum sich ein Stück von Hand nicht loslassen lässt** – (Feld, Satz) oder ``None``. ◄◄◄ Loslassen heisst: falsch
    gegriffen, es ist wieder, was es war. Ein angefangenes (``begun``) wäre danach frei und verkaufbar, als sei nichts; ein hier
    ausgebautes (``removed``) auch. Ein hier angelegtes, nie begonnenes (``made``) gab es nie – das sagt ein Grund. Stand
    an ihm je etwas erledigt (``undone``), gab es das Stück, auch wenn es zurückgenommen ist."""
    if undone:
        return "piece", ("An diesem Stück stand schon etwas erledigt, es ist nur zurückgenommen. Darum gab es das Stück. Fertig "
                         "machen und abschliessen, oder als Ausschuss verschrotten.")
    if begun or removed:
        head = ("An diesem Stück ist hier schon gearbeitet worden." if begun else
                "Dieses Stück wurde in diesem Auftrag ausgebaut.")
        return "piece", (f"{head} Losgelassen wäre es frei, als sei es gut. Fertig machen und abschliessen. Oder sperren, dann "
                         "lässt es sich mit «Bleibt bei uns» abschliessen. Ausschuss verschrotten.")
    if made and not reason:
        return "reason", ("Dieses Stück entstand in diesem Auftrag, begonnen ist es nicht. Zu viel angelegt? Mit Grund: Dann gab "
                          "es dieses Stück nie, ohne Kosten.")
    return None


def assert_let_go(why: Optional[tuple[str, str]]) -> None:
    if why is not None:
        raise (Invalid(why[1], field="reason") if why[0] == "reason" else Conflict(why[1], code="begun", field=why[0]))


def release_problem(safety: bool, involved: bool, able: bool, others: Sequence[str],
                    skills: Sequence[str] = ()) -> Optional[str]:
    """►►► **Warum diese Person die Sperre nicht aufhebt** – oder ``None`` (Inhaber 22.12.2026). ◄◄◄ Sicherheitsrelevant:
    nur eine zweite Person (``able`` = ``competences.able``), nie wer gesperrt oder geprüft hat (``involved``); sonst
    genügt eine mit Grund. Der Satz nennt, wer es darf (``others``) – und ist es niemand, was fehlt."""
    if not safety or (able and not involved):
        return None
    head = "Sicherheitsrelevant: Die Sperre hebt eine zweite Person auf, nie wer gesperrt oder geprüft hat."
    if others:
        return f"{head} Das kann {words.either(others)}."
    need = f" mit der Fähigkeit {words.either(skills)}" if skills else ""
    return (f"{head} Im Moment kann das niemand – es braucht eine weitere Person im Personal{need} (gibt der Admin). "
            "Bis dahin bleibt das Stück gesperrt.")


def assert_release(why: Optional[str], field: str) -> None:
    """Zweite Form: weist mit dem Satz von ``release_problem`` ab."""
    if why is not None:
        raise Conflict(why, code="second_person", field=field)


def unit_cost(landed: Optional[Decimal], line_quantity: Decimal, same_unit: bool, content: Decimal) -> Optional[Decimal]:
    """►► **Der Einstand eines Stücks** aus seiner Belegzeile (E6-2: Netto in Franken + Anteil der Bezugskosten). ◄◄
    Gleiche Einheit wie der Artikel: je Einheit × Inhalt; sonst zählt die Zeile die Stücke: je Einheit der Zeile.
    Ohne Zeile «ohne Preis» (``None``)."""
    if landed is None or not line_quantity:
        return None
    each = landed / line_quantity
    return (each * content if same_unit else each).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class Paper:
    """Der jüngste Auftrag zum Verschrotten eines Stücks."""

    state: str
    number: Optional[int] = None


@gates.gate("T12", error=Conflict)
def loss_problem(value: Optional[Decimal], checker: Optional[str], maker_is_checker: bool,
                 paper: Paper) -> Optional[str]:
    """►►► **Tor T12 – ein Verlust ab CHF 500 bestätigt eine zweite Person.** ◄◄◄ ``value``: der Einstand
    (``None`` = ohne Preis – zählt wie darüber). ``checker``: die zweite Person der Gesellschaft (dieselbe wie für
    Zahlungsdateien; ``None`` = niemand gesetzt, das Tor ist offen). Wer verschrottet, ist nie die zweite Person."""
    if value is not None and value < LOSS_LIMIT:
        return None
    if checker is None:
        return None
    worth = "ohne Preis" if value is None else f"Einstand CHF {value:,.2f}".replace(",", "'")
    if maker_is_checker:
        return (f"«{checker}» ist die zweite Person – verschrotten muss darum jemand anderes ({worth}), sonst prüft "
                f"niemand ein zweites Mal.")
    nr = f" {paper.number}" if paper.number else ""
    if paper.state == "none":
        return (f"Verschrotten ab CHF 500 oder ohne Preis ({worth}) bestätigt «{checker}»: zuerst den Auftrag zum "
                f"Verschrotten erstellen.")
    if paper.state == "waiting":
        return f"Der Auftrag zum Verschrotten{nr} wartet auf die Unterschrift von «{checker}»."
    if paper.state == "declined":
        return f"«{checker}» hat den Auftrag zum Verschrotten{nr} abgelehnt – es braucht einen neuen."
    return None
