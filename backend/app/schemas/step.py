"""Die Schritte eines Auftrags, «Jetzt» und die Stunden (Neubau E10a, ``services/steps`` · ``now`` · ``task_time``)."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from ..domain import template as tpl
from .common import BY_HUMAN

_NR = "9-stellige Objektnummer"


class AnswerIn(BaseModel):
    """Die Antwort auf einen Prüfpunkt (E11, R29–R31)."""
    point: int = Field(ge=0, le=49, description="Welcher Prüfpunkt des Schritts – die Nummer ab 0, in der Reihe der Fassung.")
    values: list[Any] = Field([], max_length=50, description=(
        "Die Werte: «Ja/Nein» true oder false; «Zahl» eine Zahl (Punkt oder Komma); «Text» ein Satz (höchstens 500 "
        "Zeichen); «Unterschrift» der Name, wer unterschreibt. An einem Stück mit Rückverfolgung «Los» so viele "
        "Werte, wie die Stichprobe des Prüfpunkts verlangt. «Foto»: keine Werte, das Foto ist ``document``."))
    document: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=(
        "9-stellige Objektnummer des Fotos (ein Dokument): bei «Foto» die Antwort selbst; am Foto geprüft (``remote``) "
        "das Bild, an dem geprüft wurde."))
    image: Optional[str] = Field(None, max_length=200, description=(
        "Nur bei «Unterschrift»: der Schlüssel der gezeichneten Unterschrift aus ``POST /erp/attachments``."))
    tool: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=(
        "Freiwillig: 9-stellige Objektnummer des Prüfmittels (ein Stück, z. B. der Messschieber) – steht im Protokoll."))
    remote: bool = Field(False, description=(
        "Am Foto geprüft statt vor Ort (R35) – nur, wenn der Prüfpunkt es erlaubt und der Artikel nicht "
        "sicherheitsrelevant ist; dann mit ``document``."))


class UseIn(BaseModel):
    """Womit ein Eintrag «Womit» des Schritts gemacht ist (E12): die gescannten Quellen."""
    use: int = Field(ge=0, le=19, description="Welcher Eintrag «Womit» des Schritts – die Nummer ab 0, in der Reihe der Fassung.")
    pieces: list[int] = Field([], max_length=20, description=(
        f"{_NR}n der Stücke, aus denen genommen wird (Material, der Reihe nach, jedes höchstens bis zu seinem Rest) "
        "bzw. genau eines, das belegt wird (Betriebsmittel)."))
    quantity: Optional[str] = Field(None, max_length=20, description=(
        "Nur bei Nacharbeit: wie viel Material zusätzlich gebraucht wurde, in der Einheit des Artikels. Sonst leer – beim "
        "ersten Mal steht die Menge in der Vorlage, und bei Nacharbeit ist sie schon verbaut."))
    scanned: bool = Field(False, description="Die Quellen wurden eben gescannt (true) – sonst braucht Material einen Grund (ein Betriebsmittel nicht).")
    reason: Optional[str] = Field(None, max_length=2000, description=(
        "Warum ohne Scan (höchstens 2000 Zeichen) – nur nötig, wenn nicht gescannt."))


class DoneIn(BaseModel):
    """«‹Schritt› erledigen» an einem Stück (oder am Auftrag ohne Stück)."""
    uses: list[UseIn] = Field([], max_length=20, description=(
        "Womit (E12): je Eintrag «Womit» des Schritts die gescannten Quellen – jeder ist Pflicht, bei Nacharbeit nur ein Betriebsmittel. Reicht der Rest "
        "nicht, geht «erledigt» nicht (die Zeile «gebraucht | frei | fehlt»)."))
    answers: list[AnswerIn] = Field([], max_length=20, description=(
        "Die Antworten auf die Prüfpunkte, die beantwortet, wer den Schritt macht – jeder ist Pflicht (R31)."))
    piece: Optional[int] = Field(None, description=(
        f"{_NR} des Stücks, an dem der Schritt erledigt ist – leer nur an einem Auftrag ohne Stücke."))
    scanned: bool = Field(False, description=(
        "Das Stück wurde eben gescannt (true). Ohne Scan nachgetragen braucht ein Stück mit Rückverfolgung "
        "«einzeln» oder «Los» einen Grund."))
    reason: Optional[str] = Field(None, max_length=2000, description=(
        "Warum ohne Scan (höchstens 2000 Zeichen) – nur nötig, wenn nicht gescannt."))
    risk: Optional[str] = Field(None, max_length=500, json_schema_extra=BY_HUMAN, description=(
        "Warum sicherheitsrelevantes Material ohne gute Prüfung trotzdem eingebaut wird (höchstens 500 Zeichen). Nur nötig an einem "
        "Auftrag ohne Stücke für einen Kunden; der Satz der Abweisung sagt es."))


class SkipIn(BaseModel):
    """«Nicht nötig» an einem «manchmal»-Schritt – für alle Stücke, die ihn noch nicht erledigt haben."""
    reason: str = Field(min_length=1, max_length=2000, description=(
        "Warum der Schritt nicht nötig ist (höchstens 2000 Zeichen), z. B. «Kein Rost am Träger»."))


class UndoIn(BaseModel):
    """Eine Tatsache zurücknehmen – wer es eben selbst tat, ohne Grund; sonst mit Grund."""
    reason: Optional[str] = Field(None, max_length=2000, description=(
        "Warum zurücknehmen (höchstens 2000 Zeichen) – leer nur gleich nach dem eigenen Tipp."))


class CheckIn(BaseModel):
    """Die zweite Prüfung an einem Stück (T3) – wer den Schritt dort gemacht hat, nur mit Grund."""
    piece: Optional[int] = Field(None, description=(
        f"{_NR} des Stücks – leer nur an einem Auftrag ohne Stücke."))
    answers: list[AnswerIn] = Field(max_length=20, description=(
        "Die Antworten auf die Prüfpunkte «jemand anderes» dieses Schritts – jeder ist Pflicht."))
    reason: Optional[str] = Field(None, max_length=2000, description=(
        "Nur wenn allein prüft, wer an diesem Schritt gearbeitet hat: warum niemand anderes prüft (höchstens 2000 Zeichen). "
        "Er steht mit dem Namen an der Prüfung, im Verlauf und im Prüfprotokoll. Sonst leer."))


class CorrectIn(BaseModel):
    """Eine Antwort berichtigen (R30) – eine neue Antwort mit Grund, die alte bleibt sichtbar."""
    answer: AnswerIn = Field(description="Die richtige Antwort (derselbe Prüfpunkt).")
    reason: str = Field(min_length=1, max_length=2000, description="Warum berichtigt (höchstens 2000 Zeichen).")


class DropIn(BaseModel):
    """Einen Prüfpunkt für diesen Auftrag weglassen (R37) – gilt erst, wenn eine zweite Person bestätigt (T8)."""
    point: int = Field(ge=0, le=49, description="Welcher Prüfpunkt des Schritts – die Nummer ab 0.")
    reason: str = Field(min_length=1, max_length=2000, description="Warum er wegfällt (höchstens 2000 Zeichen).")


class WithdrawIn(BaseModel):
    """Ein verlangtes Weglassen zurückziehen (wer es verlangte) bzw. ablehnen (die zweite Person)."""
    reason: str = Field(min_length=1, max_length=2000, description="Warum der Prüfpunkt doch bleibt (höchstens 2000 Zeichen).")


class OtherIn(BaseModel):
    """«Anders gemacht» (R38) – eine Abweichung mit Grund; berührt sie Geld, fragt das System «verrechnen?»."""
    step: Optional[int] = Field(None, ge=1, le=9999, description="Welcher Schritt (seine feste Nummer ``n``) – leer: der Auftrag als Ganzes.")
    piece: Optional[int] = Field(None, description=f"{_NR} des Stücks – leer: alle bzw. ohne Stück.")
    reason: str = Field(min_length=1, max_length=2000, description=(
        "Was anders war (höchstens 2000 Zeichen), z. B. «Zusätzliche Verstärkung eingeschweisst»."))
    money: bool = Field(description="Berührt es Geld (mehr Arbeit, mehr Material)? Dann folgt «verrechnen?».")


class AddIn(BaseModel):
    """Ein Schritt dazu, nur in diesem Auftrag (R86) – die Vorlage ändert sich nicht."""
    after: int = Field(ge=0, le=9999, description=(
        "Nach welchem Schritt er kommt: dessen feste Nummer ``n``, 0 = am Anfang. Nur, wo danach noch nichts erledigt ist "
        "(``StepsOut.places``)."))
    step: dict[str, Any] = Field(description=tpl.STEP)
    reason: str = Field(min_length=1, max_length=2000, description=(
        "Warum er nötig ist (höchstens 2000 Zeichen), z. B. «Riss am Träger gefunden»."))
    money: bool = Field(False, description=(
        "Berührt es Geld (mehr Arbeit, mehr Material)? Dann folgt «verrechnen?». Nur, solange sich die Positionen ändern "
        "lassen (``StepsOut.may_charge``)."))


class BillIn(BaseModel):
    """«Verrechnen?» zu einer Abweichung (R38) – eine Position am Auftrag: mit Preis verrechnet, 0 als Kulanz."""
    text: str = Field(min_length=1, max_length=500, description="Die Bezeichnung der Position (1–500 Zeichen).")
    quantity: str = Field("1", max_length=20, description="Die Menge, grösser als 0 – z. B. «2.5».")
    unit: Optional[str] = Field(None, max_length=20, description="Die Einheit wie an jeder Position; leer = Stück.")
    price: str = Field(max_length=20, description=(
        "Der Preis je Einheit NETTO in CHF – «0» heisst Kulanz (die Position steht mit Preis 0 und Grund Kulanz)."))
    kind: Literal["goods", "work"] = Field("work", description="Ware (goods) oder Arbeit (work).")


class UseBillIn(BaseModel):
    """Eine Entnahme verrechnen (unser Material beim Kunden) oder anrechnen (Material des Kunden bei uns) – eine
    Position am Auftrag (E12, R16)."""
    text: str = Field(min_length=1, max_length=500, description="Die Bezeichnung der Position (1–500 Zeichen).")
    quantity: str = Field("1", max_length=20, description="Die Menge, grösser als 0 – z. B. «0.6».")
    unit: Optional[str] = Field(None, max_length=20, description="Die Einheit wie an jeder Position; leer = Stück.")
    price: str = Field(max_length=20, description=(
        "Der Preis je Einheit NETTO in CHF: verrechnen über 0, anrechnen mit Minus («-12.50») – nie 0 (dann «im "
        "Preis enthalten» bzw. «beigestellt»)."))


class IncludeIn(BaseModel):
    """Entnahmen sind im Preis enthalten (unser Material) bzw. beigestellt (Material des Kunden) – je genau einmal."""
    uses: list[int] = Field(min_length=1, max_length=200, description="Die Ids der Entnahmen (``material[].id``).")


class DecideIn(BaseModel):
    """Eine neuere Fassung der Vorlage übernehmen oder beim Auftrag die bisherige behalten (R24)."""
    adopt: bool = Field(description=(
        "true = die neue Fassung übernehmen (nur, solange am Auftrag nichts erledigt ist); false = die bisherige "
        "behalten, mit Grund."))
    reason: Optional[str] = Field(None, max_length=2000, description=(
        "Warum (höchstens 2000 Zeichen) – Pflicht beim Behalten."))


class AnswerOut(BaseModel):
    """Eine Antwort im Protokoll – Wert, Soll, gut, wer, am Foto, Prüfmittel, Berichtigung."""
    id: int
    fact: int
    point: int
    ask: str
    form: str
    values: list[Any]
    soll: Optional[str] = None
    good: Optional[bool] = None
    document: Optional[int] = None
    image: Optional[str] = None
    remote: bool = False
    tool: Optional[int] = None
    by: Optional[str] = None
    at: datetime
    second: bool = False
    #: Der Prüfpunkt verlangt jemand anderes, geprüft hat, wer daran arbeitete – ``reason`` sagt, warum (T3).
    alone: bool = False
    #: Berichtigt: die Antwort, die sie ersetzt, und warum.
    corrects: Optional[int] = None
    reason: Optional[str] = None
    #: Ersetzt durch eine Berichtigung (die gültige ist die jüngste).
    replaced: bool = False
    may_correct: bool = False


class DeviationOut(BaseModel):
    """Eine Abweichung im Auftrag mit ihren Entscheiden (E11)."""
    id: int
    #: ``early`` · ``drop`` · ``skip`` · ``other`` · ``adopt`` · ``keep`` · ``added`` (der Schritt ``step`` gilt nur hier, R86).
    kind: str
    step: Optional[int] = None
    point: Optional[int] = None
    piece: Optional[int] = None
    what: Optional[str] = None
    reason: Optional[str] = None
    money: bool = False
    by: Optional[str] = None
    at: datetime
    #: Braucht eine zweite Person (T8) – und wer bestätigte.
    needs_confirm: bool = False
    confirmed_by: Optional[str] = None
    may_confirm: bool = False
    confirm_problem: Optional[str] = None
    #: «Verrechnen?» – entschieden: die Position (Nummer, verrechnet oder Kulanz).
    billed: Optional[str] = None
    may_bill: bool = False
    unbilled: Optional[str] = Field(None, description="Ein Schritt dazu «mit Geld», und die Kundschaft sagte Ja, bevor es verrechnet war.")
    #: Gilt nicht mehr (die Tatsache dahinter ist zurückgenommen).
    void: bool = False
    #: Es ging hinaus, obwohl etwas dagegen sprach (``going_out``) – ``reason`` sagt, warum und was.
    unchecked: bool = False
    #: Ein verlangtes Weglassen: zurückziehen bzw. ablehnen – und wer es tat, mit Grund.
    may_withdraw: bool = False
    withdrawn_by: Optional[str] = None
    withdrawn_reason: Optional[str] = None


class VersionProposalOut(BaseModel):
    """Eine neuere gültige Fassung der Vorlage (R24) – übernehmen oder behalten."""
    version_nr: str
    name: str
    reason: str
    #: Sie ändert eine Prüfung.
    checks_changed: bool
    #: Sie ändert höchstens die Unterlagen: übernehmen geht immer, und der Schluss wartet nicht darauf.
    documents_only: bool = False
    may_adopt: bool
    adopt_problem: Optional[str] = None


class PointOut(BaseModel):
    """Ein Prüfpunkt, wie er am Schritt gilt."""
    j: int
    ask: str
    form: str
    by: str
    soll: Optional[str] = None
    unit: Optional[str] = None
    photo_ok: bool = False
    sample: Optional[int] = None
    if_bad: Optional[str] = None
    rework_max: Optional[int] = None
    #: Für diesen Auftrag weggelassen (bestätigt) bzw. wartet auf die Bestätigung.
    dropped: bool = False
    drop_waiting: bool = False
    #: Das Soll zum Vergleichen beim Tippen: Ja/Nein bzw. die Grenzen der Zahl (Komma als Punkt).
    expect: Optional[bool] = None
    low: Optional[str] = None
    high: Optional[str] = None


class UnitOut(BaseModel):
    """Ein Stück am Schritt – ``piece`` leer: der Auftrag ohne Stück."""
    piece: Optional[int] = None
    #: ``domain/steps.STATES``: done · skipped · next · later · check · confirm · rework · blocked · wait.
    state: str
    #: Nacharbeit: der wievielte Durchlauf und wie viele erlaubt (R32).
    rework: Optional[str] = None
    #: Wie oft der Schritt an diesem Stück schon erledigt wurde (jede Nacharbeit zählt).
    passes: int = 0
    #: Der Schritt lässt sich an diesem Stück jetzt erledigen (dran, Nacharbeit, oder vor der Prüfung – R34).
    may_do: bool = False
    #: Vor der Prüfung davor (R34): der Satz, was fehlt und dass es eine Abweichung wird.
    early: Optional[str] = None
    #: An «wartet auf Prüfung»: ich darf die zweite Prüfung machen – sonst warum nicht.
    may_check: bool = False
    #: Ich habe daran gearbeitet: ich prüfe allein und brauche einen Grund (T3).
    check_alone: bool = False
    check_problem: Optional[str] = None


class StepTaskOut(BaseModel):
    """Die Aufgabe an einem Schritt – wer dran ist."""
    key: str
    #: Wer daran ist, wer zuerst kam zuerst (am Schritt auch mehrere); die Namen der anderen, ohne mich.
    holders: list[int] = []
    holder_names: list[str] = []
    mine: bool = False
    #: Frei, und ich darf und kann sie – «Nehmen».
    offered: bool = False
    #: Jemand trägt den Schritt, und ich darf dazu – «Mitmachen» (auch ohne die Fähigkeit).
    join: bool = False
    #: Was Mitmachen nach sich zieht – wer mitmacht, prüft diesen Schritt nicht als zweite Person.
    join_note: Optional[str] = None


class SourceOut(BaseModel):
    """Ein Stück, aus dem genommen werden kann (bzw. das belegt werden kann) – mit Rest und Ort."""
    object_id: int
    rest: Optional[Decimal] = None
    lot: Optional[str] = None
    where: Optional[str] = Field(None, description="Der direkte Halter (Lagerplatz, Person, Firma) als Name.")


class UsePlanOut(BaseModel):
    """Ein Eintrag «Womit» am Schritt (E12) – Material mit Menge oder ein Betriebsmittel, mit der Zeile (R39)."""
    j: int
    article: int
    name: str
    unit: str
    asset: bool
    quantity: Optional[Decimal] = None
    free: Decimal = Field(description="Frei bei uns und in diesem Auftrag – der Rest der möglichen Quellen.")
    line: str = Field(description=(
        "«gebraucht … | frei … | fehlt …» für alle Stücke, an denen der Schritt noch zu machen ist – beim "
        "Betriebsmittel, wie viele es gibt; leer, wenn nichts mehr zu tun ist."))
    missing: bool = False
    absent: Optional[str] = Field(None, description=(
        "Was zuerst zu tun ist, wenn nichts da ist: der Eingang der offenen Bestellung, sonst «gefunden»; leer = es ist etwas da."))
    suggest: list[SourceOut] = Field([], description=(
        "Die Stücke, die der Server vorschlägt: die ältesten zuerst, bis die Menge gedeckt ist (R40) – beim "
        "Betriebsmittel die Stücke, die belegt werden können."))


class FactUseOut(BaseModel):
    """Was ein «erledigt» genommen oder belegt hat."""
    id: int
    use: int
    piece: int
    quantity: Optional[Decimal] = None
    unit: str = ""
    name: str = ""
    scanned: bool = False
    reason: Optional[str] = None


class StepDocumentOut(BaseModel):
    """Eine Unterlage am Schritt, oder eine der Artikelfassung – geöffnet über ``GET /erp/documents/{nr}``."""
    object_id: int
    #: «Art | Name» – leer, solange ``problem`` steht.
    name: Optional[str] = None
    mime: Optional[str] = None
    problem: Optional[str] = Field(None, description="Warum sie sich nicht öffnet: vertraulich, gelöscht oder gibt es nicht.")
    version_nr: Optional[str] = Field(None, description="Nur an einer Unterlage des Artikels (3D-Modell, Zeichnung, Zuschnitt): die Fassung («Nr-n»), die gebaut wird.")


class OrderStepOut(BaseModel):
    n: int = Field(description="Die feste Nummer des Schritts – damit nennen ihn Tatsachen, Termine, Aufgaben und Routen.")
    place: int = Field(description="Der wievielte er ist: die Nummer, die man sieht.")
    what: str
    text: Optional[str] = None
    who: list[str]
    #: Ein Schlüssel aus ``domain/template.WHERE`` – das Wort zeigt die Oberfläche (``TEMPLATE_WORDS``).
    where: Optional[Literal["here", "customer", "away"]] = None
    sometimes: Optional[bool] = None
    #: Die Unterlagen – nach der Fassung, nach der der Auftrag läuft.
    documents: list[StepDocumentOut] = []
    units: list[UnitOut]
    #: Die Aufgabe, solange ein Stück daran steht und das Tor T2 offen ist.
    task: Optional[StepTaskOut] = None
    #: Die zweite Prüfung (T3) als eigene Aufgabe, solange ein Stück darauf wartet.
    check_task: Optional[StepTaskOut] = None
    may_skip: bool = False
    #: Die Prüfpunkte (E11).
    checks: list[PointOut] = []
    #: Womit (E12).
    uses: list[UsePlanOut] = []


class FactOut(BaseModel):
    """Eine Zeile im Protokoll – wer, wann, woran, mit oder ohne Scan, Grund."""
    id: int
    step: int
    what: str
    piece: Optional[int] = None
    kind: str
    scanned: bool
    reason: Optional[str] = None
    by: Optional[str] = None
    mine: bool = False
    at: datetime
    #: Zurücknehmbar (noch gültig, nichts danach erledigt).
    may_undo: bool = False
    #: Zurücknehmen braucht einen Grund (nicht eben selbst getan).
    undo_needs_reason: bool = True
    #: Zurückgenommen von wem und warum (nur an der aufgehobenen Tatsache).
    undone_by: Optional[str] = None
    undone_reason: Optional[str] = None
    #: Womit (E12): die Entnahmen dieses «erledigt».
    uses: list[FactUseOut] = []


class PieceUnitOut(BaseModel):
    """Ein Stück im Auftrag – mit Rückverfolgung (``single`` · ``lot`` · ``none``) für «ohne Scan»."""
    object_id: int
    article: int
    version: int
    trace: Optional[str] = None
    #: Wie viele es sind: 100 bei einer Packung zu 100 Stk, sonst 1 (6 m Rohr sind eine Stange).
    count: int = 1
    #: Gesperrt, und sicherheitsrelevant oder mit offenem Rückruf: warum ich die Sperre nicht aufhebe (``piece_release.lift_problem``).
    release_problem: Optional[str] = None
    #: Der Befund gilt nicht mehr – die Sperre wartet nur noch auf die zweite Person oder das Büro.
    release_waits: bool = False


class LostOut(BaseModel):
    """Ein Stück, das in diesem Auftrag gesperrt oder verschrottet wurde – mit Grund und Name, am Schritt, wo es geschah."""
    piece: int = Field(description="Die Objektnummer des Stücks.")
    kind: Literal["blocked", "scrapped", "out"] = Field(description="blocked = gesperrt | scrapped = verschrottet (Ausschuss) | out = mit Grund hinaus.")
    step: Optional[int] = Field(None, description="Der Schritt, an dem es geschah: der erste, der daran nicht fertig war – leer: ohne Schritte.")
    count: int = Field(1, description="Wie viele es sind: bei einer Packung ihr Inhalt, sonst 1.")
    reason: str = Field(description="Der Grund, wie er am Stück steht.")
    by: Optional[str] = Field(None, description="Wer es war.")
    at: datetime


class HoursOut(BaseModel):
    person: int
    name: str
    minutes: int


class MaterialOut(BaseModel):
    """Eine Entnahme, bei der Eigentum wechselt (E12, R16) – mit Entscheid."""
    id: int
    step: int
    source: int
    name: str
    quantity: Decimal
    unit: str
    carrier: Optional[int] = Field(None, description="Das Stück, in das verbaut wurde – leer: am Auftrag.")
    way: Literal["to_customer", "from_customer"] = Field(description=(
        "to_customer = unser Material beim Kunden (verrechnen oder im Preis) | from_customer = Material des Kunden "
        "in unserem Stück (anrechnen oder beigestellt)."))
    value: Optional[Decimal] = Field(None, description="Der Einstand der Entnahme in CHF (R72) – leer: ohne Preis.")
    decision: Optional[Literal["bill", "included"]] = None
    line: Optional[str] = Field(None, description="Die Position, wenn verrechnet bzw. angerechnet.")
    may_decide: bool = False


class PlaceOut(BaseModel):
    """Wo ein Schritt dazukommen kann (R86)."""
    after: int = Field(description="Nach diesem Schritt (feste Nummer), 0 = am Anfang.")
    hint: Optional[str] = Field(None, description="Der Hinweis, wenn er ohne eigene Prüfung nach der letzten Prüfung stünde.")


class StepsOut(BaseModel):
    """►►► **Der Ablauf eines Auftrags** – je Schritt der Stand je Stück, die Aufgabe, das Protokoll, die Stunden. ◄◄◄"""
    #: Womit die Vorlage beginnt: ``none`` · ``new`` · ``existing``.
    start: str
    #: Lassen sich jetzt neue Stücke anlegen (Start ``new``, das Geld vorher ist da, noch nie eines angelegt)?
    may_make: bool = False
    steps: list[OrderStepOut]
    #: Wo ein Schritt dazukommen kann, nur in diesem Auftrag – leer: nirgends.
    places: list[PlaceOut] = []
    #: Fragt ein Schritt dazu «verrechnen?» – nur, solange sich die Positionen noch ändern lassen.
    may_charge: bool = False
    pieces: list[PieceUnitOut]
    #: Was gesperrt ist und was hier verschrottet wurde (es steckt nicht mehr im Auftrag).
    lost: list[LostOut] = []
    #: Von Hand hinaus, obwohl etwas dagegen sprach, solange es im Auftrag war (beim Schluss ist es eine Abweichung).
    outs: list[LostOut] = []
    #: Das 3D-Modell je Artikelfassung der Stücke – abgeleitet aus dem STEP-Abzug der Fassung.
    models: list[StepDocumentOut] = []
    facts: list[FactOut]
    finished: bool
    done: int
    total: int
    #: Wie viele Stücke gesperrt sind – dann heisst «fertig» nicht «alles erledigt» (R41).
    blocked: int = 0
    #: Der Satz von T2 (oder «Storniert am …»), solange nichts getan werden kann.
    lock: Optional[str] = None
    #: Stunden je Person an diesem Auftrag und jedem, der zu ihm gehört (R46) – der Admin sieht alle, sonst nur die eigenen.
    hours: list[HoursOut] = []
    #: Die Antworten auf Prüfpunkte, die jüngste zuerst (E11).
    answers: list[AnswerOut] = []
    #: Die Abweichungen, die jüngste zuerst (E11).
    deviations: list[DeviationOut] = []
    #: Eine neuere gültige Fassung der Vorlage (R24) – solange nicht entschieden.
    proposal: Optional[VersionProposalOut] = None
    #: Die Fassung, nach der der Auftrag läuft («Nr-n»).
    version_nr: Optional[str] = None
    #: Die Entnahmen mit Eigentumswechsel, über die entschieden wird (E12, R16) – die jüngste zuerst.
    material: list[MaterialOut] = []
    #: Der nächste Arbeitstag – die Vorgabe bei «Weiter am» («Ich muss warten»).
    next_day: Optional[date] = None


class SeenBy(BaseModel):
    """Eine Person, die etwas Persönliches oder Vertrauliches sieht."""
    object_id: int
    name: str = ""


class NowTaskOut(BaseModel):
    """Eine Aufgabe in «Jetzt» – kein Knopf: «Nehmen» steht am Datensatz (R78)."""
    key: str
    object_id: int
    part: str
    type: Optional[str] = None
    name: Optional[str] = None
    since: datetime
    #: Warum sie an diesem Platz steht – ein Satz für den Hover (``domain/task_order``).
    why: str = ""
    #: Am Schritt: was zu tun ist und wie weit der Auftrag ist.
    what: Optional[str] = None
    count: Optional[str] = None
    #: Der Termin des Schritts, wenn er einen hat – sonst gilt ``since`` («seit …»).
    day: Optional[date] = None
    until: Optional[date] = None
    #: So viele Aufgaben stehen an dieser Stelle (dieselbe Zeile, B27).
    n: int = 1
    #: Persönlich (nur diese Personen) und vertraulich (das Schloss) – das Zeichen vor der Zeile; ``None``: für alle.
    personal: Optional[list[SeenBy]] = None
    viewers: Optional[list[SeenBy]] = None


class NowOut(BaseModel):
    """►►► **«Jetzt»** – meine Aufgabe, die nächsten drei, die ich nehmen kann, meine laufenden Aufträge. ◄◄◄"""
    mine: Optional[NowTaskOut] = None
    next: list[NowTaskOut]
    orders: list[NowTaskOut]


class OrderHoursOut(BaseModel):
    """Stunden einer Person in einem Monat je Auftrag – ``object_id`` leer: ohne Aufgabe."""
    object_id: Optional[int] = None
    name: Optional[str] = None
    minutes: int
