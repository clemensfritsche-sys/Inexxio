"""Das Stück – was hinein- und herausgeht (``services/pieces``; Neubau E9). Jedes Feld sagt selbst, was es braucht."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import piece as dp
from .common import BY_HUMAN, NamedRef

_NR = "Objektnummer (9-stellig)"
_OWNER = (f"{_NR} der Person oder Firma, der es gehört, obwohl wir es verkaufen oder brauchen dürfen (Teile oder eine Maschine eines "
          "anderen bei uns). Es zählt nicht zu unserem Bestand. Leer oder die Nummer unserer Gesellschaft, bei der es geführt wird = es gehört uns.")
_DESIGNATION = ("Bezeichnung des Stücks, frei gewählt, höchstens 120 Zeichen, z. B. «Halle 2, 5 t». Sie steht auch auf "
                "Lieferschein und Prüfprotokoll; Internes gehört in eine Notiz.")


def _words(table: dict[str, str]) -> str:
    return ", ".join(f"{k} = {w}" for k, w in table.items())


# ─── Hinein ────────────────────────────────────────────────────────────────────────────────────────

class PieceIn(BaseModel):
    """Stücke entstehen lassen – am Artikel (Eingang vom Lieferanten, vom Kunden, gefunden)."""
    origin: Literal["supplier", "customer", "found"] = Field(description="Woher – " + _words(dp.ORIGINS))
    count: int = Field(1, description="Wie viele Stücke – je eines mit eigener Nummer (1 bis 500).")
    content: Optional[str] = Field(None, max_length=20, description=(
        "Der Inhalt je Stück in der Einheit des Artikels, z. B. «6» bei einer Stange zu 6 m; leer = 1."))
    n: Optional[int] = Field(None, ge=1, description="Die Fassung des Artikels; leer = die gültige (R27).")
    lot: Optional[str] = Field(None, max_length=100, description=(
        "«Los / Charge-Nr.» des Lieferanten – Pflicht, wenn der Artikel nach Los verfolgt wird (R12)."))
    company: Optional[int] = Field(None, description=f"{_NR} unserer Gesellschaft, bei der es eingeht; leer = der Betreiber.")
    party: Optional[int] = Field(None, description=(
        f"{_NR} des Lieferanten bzw. Kunden (Person oder Firma) – Pflicht ausser bei «gefunden»."))
    line: Optional[int] = Field(None, description=(
        "Die Ware-Zeile der Lieferantenrechnung (Id) – daraus der Einstand; leer = «ohne Preis»."))
    holder: Optional[int] = Field(None, description=(
        f"{_NR} des Orts: ein Lagerplatz (Stück), eine Person oder Firma; leer = die Gesellschaft."))
    certificate: Optional[int] = Field(None, description=(
        f"{_NR} des Zeugnisses (Dokument) – Pflicht bei Rückverfolgung Los, und Einzeln mit sicherheitsrelevant."))
    reason: Optional[str] = Field(None, max_length=500, description="Bei «gefunden» Pflicht, z. B. «Anfangsbestand».")
    designation: Optional[str] = Field(None, max_length=dp.DESIGNATION_MAX, description=(
        f"{_DESIGNATION} Nur bei einem einzigen Stück."))
    owner: Optional[int] = Field(None, description=_OWNER)
    risk: Optional[str] = Field(None, max_length=500, json_schema_extra=BY_HUMAN, description=(
        "Warum es trotzdem gleich ausserhalb liegt (höchstens 500 Zeichen). Nur nötig, wenn der Ort nicht bei uns ist und das Stück "
        "sicherheitsrelevant und ohne Zeugnis ist; der Satz der Abweisung sagt es."))


class PieceNameIn(BaseModel):
    """Was sich an einem Stück ändern lässt – was fehlt, bleibt."""
    designation: Optional[str] = Field(None, max_length=dp.DESIGNATION_MAX, description=f"{_DESIGNATION} Leer = keine.")
    owner: Optional[int] = Field(None, description=_OWNER)
    since: Optional[date] = Field(None, description=(
        "Seit wann es diesem Besitzer gehört (oder wieder uns): der Tag, ab dem Nutzen und Gefahr bei ihm sind, nicht der der Rechnung. "
        "Nie in der Zukunft, z. B. 2026-12-15. Leer = heute, beim selben Besitzer der bisherige Tag. Das Inventar per 31.12. nennt den Besitzer jenes Tages."))
    line: Optional[int] = Field(None, description=(
        "Die Belegzeile, wenn die Lieferantenrechnung nach der Ware kam: Id einer offenen Ware-Zeile dieses Lieferanten (die Route der offenen "
        "Zeilen nennt sie). Daraus kommt der Einstand. Eine gültige Belegzeile lässt sich nicht ersetzen."))
    sure: bool = Field(False, description="Ja, wenn die Rückfrage (409 `ask`: das Inventar jenes Jahres ist schon unterschrieben) beantwortet ist.")


class PlateOut(BaseModel):
    """Ein Schild zum Stück."""
    kind: str = Field(description="machine Maschine, gripper Greifer, component Bauteil, service Betreuung.")
    name: str = Field(description="Wie das Schild heisst.")
    use: str = Field(description="Wofür es ist.")
    size: str = Field(description="Breite und Höhe.")
    problem: Optional[str] = Field(description="Was noch fehlt, bis es sich drucken lässt; leer = es geht.")


class MoveIn(BaseModel):
    holder: int = Field(description=f"{_NR} des neuen Orts: ein Stück (Lagerplatz), eine Person oder eine Firma.")
    scanned: bool = Field(False, description="Mit Ziel-Scan bestätigt.")
    reason: Optional[str] = Field(None, max_length=500, json_schema_extra=BY_HUMAN, description=(
        "Warum es trotzdem hinausgeht (höchstens 500 Zeichen) – Pflicht, wenn der neue Ort nicht bei uns ist und etwas dagegen "
        "spricht: gesperrt, sicherheitsrelevant ohne gute Prüfung, offene Arbeit oder offenes Geld im Auftrag. Gesperrtes geht nie "
        "zum Kunden, bevor es einmal geliefert war. Sonst leer."))


class ReturnIn(BaseModel):
    """Ein verkauftes Stück zurücknehmen."""
    reason: str = Field(min_length=1, max_length=500, description="Warum es zurückkommt (1–500 Zeichen).")
    blocked: bool = Field(description=(
        "true: zuerst prüfen, das Stück ist gesperrt | false: in Ordnung, es ist sofort wieder frei und verkäuflich."))
    holder: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=(
        f"{_NR} des Lagerplatzes (ein Stück bei uns); leer = unsere Gesellschaft."))
    scanned: bool = Field(False, description="Das Stück wurde eben gescannt.")


class ReasonIn(BaseModel):
    reason: str = Field(min_length=1, max_length=500, description="Der Grund (Pflicht).")


class BlockIn(ReasonIn):
    also: list[int] = Field([], max_length=500, description=(
        f"{_NR}n weiterer Stücke, die mit demselben Grund gesperrt werden: was von diesem abgeteilt wurde oder aus demselben Los ist "
        "(`related` am Stück). Leer = nur dieses."))


class LetGoIn(BaseModel):
    """Ein Stück aus dem Auftrag nehmen: falsch gegriffen, oder zu viel angelegt («gab es nie»)."""
    reason: Optional[str] = Field(None, max_length=500, description=(
        "Pflicht, wenn das Stück in diesem Auftrag angelegt und nie begonnen wurde: Dann gab es dieses Stück nie. Bei einem falsch "
        "gegriffenen leer."))
    also: list[int] = Field([], max_length=500, description=(
        f"{_NR}n weiterer Stücke dieses Auftrags, für die dasselbe gilt (zu viel angelegt) – alle oder keines."))


class GripIn(BaseModel):
    piece: int = Field(description=f"{_NR} des Stücks.")
    reason: Optional[str] = Field(None, max_length=500, description=(
        "Pflicht, wenn das Stück gesperrt ist – wer es greift, hebt die Sperre damit auf (R17)."))


class MakeIn(BaseModel):
    """Die neuen Stücke eines Auftrags anlegen, der mit ihnen beginnt."""
    article: int = Field(description=f"{_NR} des Artikels, dessen Stücke entstehen – er braucht eine freigegebene Fassung.")
    count: int = Field(1, ge=1, le=500, description="Wie viele neue Stücke (1–500).")


# ─── Heraus ────────────────────────────────────────────────────────────────────────────────────────

class PieceRow(BaseModel):
    """Ein Stück in einer Liste."""
    object_id: int = Field(description=f"{_NR} des Stücks.")
    designation: Optional[str] = Field(None, description="Wie es heisst, frei gewählt – leer: keine Bezeichnung.")
    version_nr: str = Field(description="Die Fassung des Artikels, nach der es entstand (R25).")
    content: Decimal
    rest: Decimal = Field(description="Der Rest (E12, R11): Inhalt − Σ entnommen.")
    unit: str
    lot: Optional[str] = None
    origin: str = Field(description=_words(dp.ORIGIN_WORDS))
    state: str = Field(description=_words(dp.STATES))
    holder: Optional[NamedRef] = Field(None, description="Wo es liegt (der direkte Halter).")
    version_locked: bool = Field(False, description=(
        "Unser Stück, dessen Fassung gesperrt ist: es zählt nicht als Bestand und geht in keinen Auftrag (T10)."))
    cost: Optional[Decimal] = Field(None, description="Einstand in CHF; leer = ohne Preis.")
    created_at: datetime


class OrderPieceRow(PieceRow):
    """Ein Stück im Auftrag, mit dem, was «Loslassen» hier heisst."""
    may_let_go: bool = Field(True, description="Falsch gegriffen: Loslassen macht es wieder frei. Angefangenes und Ausgebautes nicht.")
    never_was: bool = Field(False, description="Hier angelegt und nie begonnen: Loslassen heisst «gab es nie» und braucht einen Grund.")


class PieceHit(PieceRow):
    """Ein Treffer der Suche der Stücke – mit seinem Namen («Nr-n Name»)."""
    name: str = Field(description="Der Name des Stücks: die Fassung seines Artikels und deren Name.")


class PieceListed(BaseModel):
    """Ein Stück in der Liste links – nur, was die Zeile zeigt (ohne Einstand)."""
    object_id: int = Field(description=f"{_NR} des Stücks.")
    name: str = Field(description="Der Name des Stücks: Bezeichnung, Fassung seines Artikels und deren Name.")
    state: str = Field(description=_words(dp.STATES))


class LinkOut(BaseModel):
    """Eine Entnahme von einer Seite gesehen (E12): das andere Stück (leer: am Auftrag), Menge, Auftrag."""
    piece: Optional[NamedRef] = None
    quantity: Optional[Decimal] = Field(None, description="Die Menge – leer: ein Betriebsmittel, belegt.")
    unit: str = ""
    order: NamedRef
    at: datetime


class RelatedOut(BaseModel):
    """Ein Stück, das beim Sperren zur Wahl steht: davon abgeteilt oder aus demselben Los."""
    object_id: int = Field(description=f"{_NR} des Stücks.")
    content: Decimal
    unit: str
    place: Optional[NamedRef] = Field(None, description="Wo es ist: der äusserste Halter, beim Kunden seine Firma; ist es ganz verbaut, worin.")
    outside: bool = Field(description="Ist es nicht bei uns?")


class PieceOut(PieceRow):
    """Ein Stück mit Ort, Herkunft, Sperre und dem Schloss «Verschrotten» (T12)."""
    name: str
    article: NamedRef
    chain: list[NamedRef] = Field(description="Die Kette der Halter, vom direkten bis zur Person oder Firma.")
    company: Optional[NamedRef] = None
    party: Optional[NamedRef] = Field(None, description="Lieferant bzw. Kunde.")
    owner: Optional[NamedRef] = Field(None, description="Wem es gehört (R15): uns, dem Kunden oder jemand anderem («Gehört»).")
    foreign: bool = Field(False, description="Gehört es jemand anderem, obwohl wir es verkaufen oder brauchen dürfen? Es zählt nicht zum Bestand.")
    may_own: bool = Field(False, description="Lässt sich «Gehört» hier setzen? Nicht bei Ware vom Kunden und Gekauftem.")
    belongs: Optional[NamedRef] = Field(None, description="Was bei «Gehört» eingetragen ist; leer = uns. Nach einem Verkauf: wem es vorher gehörte.")
    belongs_since: Optional[date] = Field(None, description="Seit wann es dem bei «Gehört» gehört (oder wieder uns); leer = es gehörte immer uns.")
    gone: bool = Field(False, description="Verkauft oder verschrottet: dann lässt sich nur noch ändern, wem es vorher gehörte.")
    manual: Optional[NamedRef] = Field(None, description="Die eigene Anleitung dieses Stücks für die Geräteseite; leer = aus der Mappe oder vom Artikel.")
    tag: str = Field(description="Was der QR auf Schild und Etikett öffnet: die Geräteseite mit Nummer und Code.")
    order: Optional[NamedRef] = Field(None, description="Der laufende Auftrag, in dem es steckt.")
    reason: Optional[str] = Field(None, description="Der Grund des Entstehens (bei «gefunden»).")
    mark_reason: Optional[str] = Field(None, description="Der Grund der Sperre, des Verschrottens oder von «gab es nie».")
    certificate: Optional[NamedRef] = Field(None, description="Das Zeugnis (Dokument im Feld piece.certificate).")
    needs_certificate: bool = False
    unchecked: Optional[str] = Field(None, description="Ging es hinaus, obwohl etwas dagegen sprach: der Grund, was es war, von wem und wann. Sonst leer.")
    delivered: Optional[date] = Field(None, description="Geliefert am (E13: der Schluss «zum Kunden»).")
    legal_until: Optional[date] = Field(None, description="Gewährleistung bis (ab der Lieferung).")
    warranty_until: Optional[date] = Field(None, description="Garantie bis, mit Verlängerungen – leer: keine.")
    work_from: Optional[date] = Field(None, description="Die letzte Reparatur nach der Lieferung: abgeschlossen am.")
    work_until: Optional[date] = Field(None, description="Gewährleistung auf die Arbeit dieser Reparatur bis – das Gerät selbst zählt ab der Lieferung.")
    line: Optional[str] = Field(None, description="Die Belegzeile, aus der der Einstand kommt.")
    may_line: bool = Field(False, description="Lässt sich die Belegzeile nachtragen (vom Lieferanten, noch ohne gültige)?")
    rented: Optional[NamedRef] = Field(None, description="Der Mietvertrag, unter dem es gerade vermietet ist (E15).")
    rented_since: Optional[date] = Field(None, description="Seit wann es vermietet ist.")
    bill: Optional[NamedRef] = Field(None, description=(
        "Die Lieferantenrechnung dieser Belegzeile: das Dokument, Name «Lieferantenrechnung <Nummer des Lieferanten>»."))
    may_block: bool = False
    related: list[RelatedOut] = Field([], description="Was beim Sperren mitgesperrt werden kann (`also`); nichts davon von selbst.")
    may_unblock: bool = False
    unblock_problem: Optional[str] = Field(None, description=(
        "Warum ich die Sperre nicht aufhebe: sicherheitsrelevant (das macht die zweite Person, der Satz nennt sie), oder noch nicht jeder ist "
        "informiert (das macht das Büro)."))
    release_note: Optional[str] = Field(None, description=(
        "Der Befund hinter der Sperre gilt nicht mehr (berichtigt oder zurückgenommen) – von wem und warum."))
    may_return: bool = Field(False, description="Verkauft und geliefert – es lässt sich zurücknehmen.")
    sold_order: Optional[NamedRef] = Field(None, description="Der Auftrag, mit dem es geliefert wurde – dort steht die Gutschrift.")
    may_split: bool = Field(False, description="Lässt sich ein Teil abteilen – frei bei uns oder in seinem laufenden Auftrag?")
    may_restore: bool = Field(False, description="Verschrottet oder «gab es nie» – ich darf es zurücknehmen, mit Grund.")
    restore_problem: Optional[str] = Field(None, description="Verschrottet, aber ich nehme es nicht zurück: warum nicht, und wer es darf.")
    may_scrap: bool = False
    scrap_problem: Optional[str] = Field(None, description="Warum (noch) nicht verschrotten – Tor T12.")
    may_paper: bool = Field(False, description="Kann ich den Auftrag zum Verschrotten für die zweite Person erstellen?")
    paper: Optional[NamedRef] = Field(None, description="Der jüngste Auftrag zum Verschrotten.")
    paper_state: str = Field("none", description="none, waiting, signed, declined.")
    inside: list[LinkOut] = Field([], description="Steckt in (E12): wohin aus diesem Stück genommen wurde.")
    contains: list[LinkOut] = Field([], description="Enthält (E12): was in dieses Stück verbaut bzw. dabei belegt wurde.")
    lot_inside: list[LinkOut] = Field([], description=(
        "Wo steckt das Los? (E12): wohin aus irgendeinem Stück desselben Loses genommen wurde – nur mit Los."))
    removed: list[LinkOut] = Field([], description="Ausgebaut (E14): was aus diesem Stück herauskam.")
    removed_from: list[LinkOut] = Field([], description="Ausgebaut aus (E14): das Gerät, aus dem es kam.")


class OpenLineOut(BaseModel):
    """Eine Ware-Zeile einer gebuchten Lieferantenrechnung, auf der noch etwas eingehen kann."""
    id: int = Field(description="Die Id der Belegzeile – so in ``line`` des Eingangs.")
    bill: str = Field(description="Die Nummer der Lieferantenrechnung, wie gedruckt.")
    text: str
    quantity: Decimal
    unit: str
    left: Decimal = Field(description="Was noch offen ist: in der Einheit des Artikels, sonst in Stücken.")
    same_unit: bool = Field(description="Gleiche Einheit wie der Artikel? Sonst zählt die Zeile Stücke.")


class StockOut(BaseModel):
    """Der Bestand am Artikel: «frei bei uns» (R14) und die Stücke."""
    free: Decimal = Field(description="Frei bei uns – der Rest der freien Stücke.")
    unit: str
    min_stock: Optional[Decimal] = None
    below: bool = Field(False, description="Unter dem Mindestbestand – dann ist «Nachbestellen» eine Aufgabe.")
    by_state: dict[str, int] = Field(description="Wie viele Stücke je Zustand.")
    pieces: list[PieceRow] = Field(description="Die Stücke, die jüngsten zuerst (höchstens 200).")
    may_receive: bool = Field(description="Hat der Artikel eine Fassung, nach der Stücke entstehen können?")
    receive_problem: Optional[str] = None
    needs_lot: bool = False
    needs_certificate: bool = False
    company: Optional[NamedRef] = Field(None, description="Unsere Gesellschaft, bei der ein Eingang ohne andere Angabe geführt wird.")


class SplitIn(BaseModel):
    """Einen Teil eines Stücks abteilen (E13)."""
    quantity: str = Field(max_length=20, description=(
        "Wie viel abgeteilt wird – in der Einheit des Artikels, über 0 und weniger als der Rest, höchstens drei "
        "Nachkommastellen («2.5»)."))
