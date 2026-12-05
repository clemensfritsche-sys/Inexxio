"""Prozessschrittmodule – die API-Form, **einmal** für Artikel und Auftrag.

Es ist derselbe Prozess, nur an zwei Orten (PROCESS_CORE.md §8): am Artikel als Vorlage,
im Auftrag als das, was läuft. Zwei Schemas dafür wären zwei Wahrheiten, die genau so
lange gleich bleiben, bis jemand eines von beiden erweitert.

**Der Übergang steht nicht drin.** Er gehört zum Modultyp (``domain/modules``) und wird
beim Anlegen von dort genommen. Ein Feld dafür wäre eine Eingabe, deren einzige richtige
Antwort schon feststeht – und deren falsche einen Prozess ergäbe, der nicht läuft.
"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field

from ..domain import modules
from .place import PlaceRef


class ModuleFacts(BaseModel):
    """**Was ein gespeicherter Schritt aus der Registry mitbringt** – für beide Orte.

    Beschriftung, Farbfamilie und «ist das ein Ausgang?» hängen ausschliesslich am
    Modultyp (``domain/modules``). Sie stehen darum hier und werden **abgeleitet**, nie
    gespeichert: eine Spalte daneben wäre eine zweite Aussage darüber, was dieses Modul
    ist, und die erste falsche Eingabe liesse beide auseinanderlaufen.

    **Die Farbe reist mit dem Schritt.** Vorher tat sie das nicht: die Oberfläche holte
    sie aus dem Modul-Katalog, und den lädt nur der Editor. Im **freigegebenen** Auftrag
    stand darum keine Farbe zur Verfügung, und ein stiller Rückfall machte jedes Modul zu
    dem Ton, der zufällig der erste in der Liste war – die Aussonderung sah nach dem
    Freigeben aus wie eine Datenerfassung. Als Feld der Antwort kann sie nicht mehr
    fehlen; ein Aufrufer, der sie vergisst, ist nicht mehr möglich.
    """

    model_config = ConfigDict(from_attributes=True)

    module_type: str
    config: Optional[dict] = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def name(self) -> Optional[str]:
        """**Wie der Schritt heisst** – der erste Punkt der Anleitung (Verbrauch) bzw. der
        erste Erfassungspunkt; leer = wie das Modul (``modules.name_of``)."""
        return modules.name_of(self.config)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def label(self) -> str:
        """Wie das Modul heisst – aus der Registry, nicht aus einer Spalte."""
        return modules.label(self.module_type)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def tone(self) -> str:
        """Die Farbfamilie des Modultyps. Ein Wort; die Werte kennt die Oberfläche."""
        return modules.get(self.module_type).tone

    @computed_field  # type: ignore[prop-decorator]
    @property
    def terminal(self) -> bool:
        """Ist dies ein **Ausgang**? Dann steht dahinter nichts mehr – und kein Ende."""
        return modules.get(self.module_type).terminal

    @computed_field  # type: ignore[prop-decorator]
    @property
    def moves(self) -> bool:
        """**Bringt dieses Modul die Stücke woandershin?** Daraus folgt der Ziel-Scan.

        Die Frage reist **mit dem Schritt**: den Modul-Katalog lädt nur der Editor.
        """
        return modules.get(self.module_type).moves

    @computed_field  # type: ignore[prop-decorator]
    @property
    def verifies(self) -> bool:
        """**Muss die Instanz vor der Eingabe gescannt werden?**

        Ein Scan beantwortet «habe ich das richtige physische Ding vor mir» – er gilt dem
        Etikett am Ding, bevor jemand etwas **damit** tut. Ein Modul ohne physischen
        Bezug (ein reiner Rechenschritt, eine Freigabe am Schreibtisch) tut mit dem Stück
        gar nichts; dort wäre der Scan eine Geste ohne Aussage.

        Durchgesetzt wird es serverseitig (``process._verified_instance``) – diese Angabe
        ist die **freundliche Hälfte**: sie sagt der Oberfläche, ob sie ein Scan-Tor oder
        schlicht eine Bestätigung zeigt. Sie reist **mit dem Schritt**, wie Farbe und
        Beschriftung: den Modul-Katalog lädt nur der Editor.
        """
        return modules.get(self.module_type).requires_verification

    @computed_field  # type: ignore[prop-decorator]
    @property
    def guides(self) -> bool:
        """**Trägt dieser Schritt eine Anleitung?** (``Module.guides``, heute der Verbrauch)"""
        return modules.get(self.module_type).guides

    @computed_field  # type: ignore[prop-decorator]
    @property
    def equips(self) -> bool:
        """**Unterlagen und Hilfsmittel?** (``Module.equips``, Verbrauch und Datenerfassung)"""
        return modules.get(self.module_type).equips


class ModuleInput(BaseModel):
    """Ein Prozessschrittmodul, wie es der Entwurf schickt.

    **Keinen Namen.** Wie ein Modul heisst, sagt sein Typ (``domain/modules``) – ein
    Eingabefeld daneben hätte genau eine richtige Antwort und war trotzdem Pflicht
    (Testnotiz #682). Es war zugleich die Quelle der Meldung «String should have at
    least 1 character»: ein leer gelassenes Feld, das der Anwender gar nicht sehen
    wollte (#686).

    Die **Identität** eines Moduls ist seine ``id``, vergeben beim Anlegen (#687) – sie
    steht hier nicht, weil der Entwurf noch keine hat.

    **Die Konfiguration ist bewusst ein freier Satz Werte.** Was darin stehen darf,
    entscheidet der Modultyp (``domain/modules.Module.clean_config``) – und *nur* er.
    Eine Feldliste hier wäre eine zweite Aussage darüber, und sie war es auch: sie kannte
    ``points`` und sonst nichts, also verwarf Pydantic beim Eintreffen stillschweigend
    ``mode`` (Verschrotten ↔ Sperren) und ``sample`` (die Stichprobe). Beide Angaben
    kamen nie an, beide Vorgaben galten immer – ohne eine einzige Fehlermeldung.
    Geprüft wird jetzt dort, wo die Regel steht, mit einem Satz statt einem Feldpfad.

    ►►► **Beschrieben wird sie trotzdem – aus derselben Stelle.** ◄◄◄ Das Schema dieser Form
    nennt die Modultypen (``enum``) und je Typ die Form seiner Konfiguration
    (``x-config-by-module-type``, aus ``Module.config_schema`` neben ``clean_config``). Eine
    Erweiterung (``x-…``) statt ``oneOf``: geprüft wird ohnehin im Modul, und die generierten
    Typen der Oberfläche bleiben ein Satz Werte. So liest die KI aus der Route, was ein Modul
    braucht (``handgriff.operations``) – ein neues Modul erscheint dort von selbst.
    """

    module_type: str = Field(
        description="Der Modultyp: " + ", ".join(f"{k} = {modules.label(k)}" for k in modules.KEYS),
        json_schema_extra={"enum": list(modules.KEYS)})
    config: Optional[dict[str, Any]] = Field(
        default=None,
        description="Die Einstellungen des Moduls – ihre Form je Modultyp steht unter "
                    "«x-config-by-module-type».",
        json_schema_extra={"x-config-by-module-type": modules.config_schemas()})


class AidInstance(BaseModel):
    """Eine Instanz eines Hilfsmittels und wo sie liegt (``None``: kein gemeinsamer Ort)."""
    object_id: int
    place: Optional[PlaceRef] = None


class StepDocument(BaseModel):
    """Eine Unterlage am Schritt: Nummer und Name (ein abgeschlossenes heisst «vertraulich»)."""
    object_id: int
    name: str


class StepAid(BaseModel):
    """►► **Ein Hilfsmittel am Schritt** (``services/workstep.aids``) – ein Artikel mit dem Ort
    seiner Instanzen. Gezeigt, nie verbraucht. ◄◄"""
    article_object_id: int
    name: str
    instances: list[AidInstance] = Field(default_factory=list)


class ModuleTypeInfo(BaseModel):
    """Ein wählbarer Modultyp – für die Oberfläche, damit sie die Liste nicht nachbaut.

    ``tone`` ist die **Farbfamilie** des Modultyps (``domain/modules``). Sie kommt mit,
    weil sie zum Modul gehört: ein neuer Typ soll ein Eintrag in der Registry sein und
    kein Eingriff in die Oberfläche.

    ``terminal`` sagt, dass hinter diesem Modul nichts mehr stehen kann – es ist ein
    **Ausgang**, kein Durchgang. Es ist dieselbe Eigenschaft, aus der die Freigabe ihren
    Fehler zieht (``domain/chain``) und das Prozessbild sein Ende; die Oberfläche bietet
    daraufhin gar nicht erst an, etwas dahinter zu setzen. Eine Regel, drei Wirkungen –
    ein neuer Modultyp erbt alle drei, ohne eine Zeile dafür.
    """

    key: str
    label: str
    tone: str
    terminal: bool = False
    #: Anleitung (``Module.guides``) · Unterlagen und Hilfsmittel (``Module.equips``) – der
    #: Editor bietet die Felder nur dort an.
    guides: bool = False
    equips: bool = False


class CaptureTypeInfo(BaseModel):
    """Ein wählbarer Erfassungspunkt-Typ."""

    key: str
    label: str


class ModuleCatalog(BaseModel):
    """Was sich modellieren lässt. **Eine** Antwort für beide Definitionsorte."""

    modules: list[ModuleTypeInfo] = Field(default_factory=list)
    capture_types: list[CaptureTypeInfo] = Field(default_factory=list)


class PointModel(BaseModel):
    """Das Mass im 3D-Modell, das ein Soll-Ist-Punkt prüft (``domain/step``)."""

    document: int
    dim: str


class CapturePoint(BaseModel):
    """Ein gespeicherter Erfassungspunkt, so wie ihn die Laufzeit ausfüllt.

    **Alle sind Pflicht** – bestätigt wird erst, wenn jeder ausgefüllt ist.
    """

    key: str
    label: str
    type: str
    target: Optional[float] = None
    tolerance: Optional[float] = None
    #: **Worin wird gemessen?** (mm · kg · °C …) Ein freies, kurzes Wort, keine Liste
    #: (``domain/capture_types/measure``).
    unit: Optional[str] = None
    #: Abweichung nach unten, nur wenn sie anders ist als ``tolerance`` (nach oben).
    below: Optional[float] = None
    #: Das Mass im 3D-Modell: ``{"document": Nummer, "dim": Kennung}`` (``domain/step``).
    model: Optional[PointModel] = None


class PaymentAddress(BaseModel):
    """Die Rechnungsadresse des Zahlenden, **wie der Zahlungsdienst sie erwartet**.

    Sie kommt aus dem ERP und wird dort gepflegt – hier steht sie nur, damit niemand sie
    ein zweites Mal abtippt. ``None`` an der Stelle, an der dieses Objekt steht, heisst
    ehrlich «wir haben keine»; dann fragt das Formular sie.
    """

    line1: str
    line2: Optional[str] = None
    postal_code: str
    city: str
    #: ISO-3166-2, aus ``services/address.iso2`` – der Dienst kennt keine Ländernamen.
    country: str


class PaymentBilling(BaseModel):
    """**Was wir über den Zahlenden schon wissen.** Jedes Feld darf fehlen.

    Es sind bewusst nur die drei, die ein Zahlungsformular sonst erfragt. Alles Weitere
    (Telefon, Lieferadresse, Firma) braucht eine Zahlung nicht – und was eine Zahlung
    nicht braucht, geht einem Zahlungsdienst nichts an.
    """

    name: Optional[str] = None
    email: Optional[str] = None
    address: Optional[PaymentAddress] = None


class PaymentSetup(BaseModel):
    """►►► **Alles, was UNSERE Bezahlkarte braucht** – und nichts, was ihr fehlt. ◄◄◄

    Kein Zustand am Geldvorgang: das Vorbereiten ändert dort keine Zeile. Gebucht wird
    erst, wenn das Geld wirklich da ist, und das meldet der Webhook – nicht der Browser
    des Zahlenden.

    Der **öffentliche Schlüssel reist mit**, statt zur Bauzeit im Frontend zu stehen: die
    Website ist ein statischer Export, eine Variable darin wäre beim Schlüsselwechsel eine
    zweite Stelle – und ein Aufruf, der das Geheimnis holt, holt den Schlüssel gleich mit.
    """

    #: Der Faden zur Zahlungsabsicht – nur für den Zahlenden, steht nirgends sonst.
    client_secret: str
    publishable_key: str
    #: Der offene Betrag, **schon gerundet und formatiert** (``currency.money``).
    amount: str
    currency: str
    #: ►►► **Welche Rechnung bezahlt wird** ◄◄◄ – kassiert wird über **eine** Rechnung,
    #: nicht über einen Saldo (Karte, Beschreibung beim Dienst, Metadaten).
    invoice: str = ""
    billing: PaymentBilling


class TransferInfo(BaseModel):
    """►►► **Wie man diese Rechnung überweist** (Testnotiz #865). ◄◄◄

    Die dritte Bezahlart ist **keine Buchung, sondern eine Auskunft**: «Jetzt bezahlen»
    löst etwas aus, «Zahlung erfassen» schreibt etwas auf – eine Überweisung braucht
    *Angaben*, damit der Zahlende sie selbst auslöst. Darum steht hier auch kein Verb.

    **Klartext UND Code, nicht entweder-oder**: der QR spart das Abtippen, die
    Bankverbindung ist der Weg, wenn die Kamera nicht mitspielt. Wo es keinen Code geben
    kann, steht ``problem`` – ein Grund, keine leere Fläche.
    """

    #: Unsere Kontonummer. ``None`` heisst «steht am Unternehmen nicht» – dann sagt es
    #: ``problem``, und der Grund ist dieselbe Prüfung (``qrbill.problem``).
    iban: Optional[str] = None
    creditor: str
    #: Die **Creditor Reference** (``RF…``, ISO 11649) aus der Rechnungsnummer – so kommt
    #: die Zahlung mit unserem Beleg zurück, ohne QR-IBAN und ohne Abtippen.
    reference: str
    #: Schon gerundet und formatiert (``currency.money``) – die Karte rechnet nicht.
    amount: str
    currency: str
    invoice: str
    #: Die **Swiss QR-Rechnung** als fertiges SVG. ``None``, wenn ``problem`` gesetzt ist.
    qr: Optional[str] = None
    problem: Optional[str] = None


class StepConfirm(BaseModel):
    """«Bestätigen» an einem Modul — **ein Wertesatz je Einzelinstanz**.

    ``values`` ist zweistufig: **Nummer der Einzelinstanz** → (Punkt-``key`` → Wert).
    Erwartet wird genau ein Satz je **gezogenem** Stück; zu viele oder zu wenige werden
    abgewiesen (``process._captures_for``).

    **Der Scan verifiziert die Instanz, die Erfassung gilt der Einzelinstanz.** Beides
    hier nebeneinander zu haben ist der ganze Punkt: ``instance_object_id`` ist die
    verifizierte Instanz (eine – das Etikett klebt am physischen Ding),
    ``values`` sind ihre n Messungen. Wäre es ein flacher Satz, entstünden aus einer
    Messung n gleiche Zeilen, und der Nachweis behauptete Messungen, die niemand gemacht
    hat.

    Ein Modul ohne Erfassungspunkte (Aussondern) bekommt einen **leeren** Satz – dort ist
    der Scan die Bestätigung, und ein Wert wäre ein Nachweis über nichts.

    ``verification`` sagt **wie** verifiziert wurde – gescannt oder von Hand eingegeben.
    Beides ist eine Bestätigung, und beides steht im Log; ohne den Vermerk wäre die
    Tastatur eine stille Umgehung der Scan-Pflicht statt ihrer Alternative.

    ``sources`` sind die Instanzen, aus denen ein **Verbrauchsmodul** nehmen soll – die
    Kisten, die der Lagerist gescannt hat. Es ist bewusst **keine Mengenangabe**: wie
    viel gebraucht wird, sagt die Stückliste des Moduls, und eine zweite Stelle dafür
    wäre ein zweiter Massstab. Leer heisst «der ganze freie Bestand, älteste zuerst».
    """

    values: dict[str, dict[str, Any]] = Field(default_factory=dict, description="Je gezogener Einzelinstanz (Nummer) die Werte der Erfassungspunkte (Schlüssel → Wert); ohne Erfassungspunkte leer.")
    instance_object_id: Optional[int] = Field(None, description="Objektnummer der verifizierten Instanz – das Etikett, das gescannt wurde.")
    verification: Optional[str] = Field(None, description="Wie verifiziert wurde: 'scan' oder 'manual' (Nummer von Hand eingegeben).")
    sources: list[int] = Field(default_factory=list, description="Nur Verbrauch: Objektnummern der Instanzen (Kisten), aus denen genommen wird; leer = ältester freier Bestand zuerst.")
    #: **Der gescannte Zielort** eines Bewegungsmoduls – die Objektnummer des Halters.
    #: Mit Ziel in der Definition die **Verifikation** (``Bewegen.movement_for``), sonst die
    #: **Wahl** – dann Pflicht.
    place: Optional[int] = Field(None, description="Nur Bewegen: Objektnummer des gescannten Zielorts (Halter) – Pflicht, wenn das Modul kein Ziel vorgibt.")
    # **Kein «womit».** Eine Spedition zu beauftragen ist ein eigener Geldvorgang
    # (Modul «Zahlung»); dieses Feld sagt allein, wohin.


class RecordValue(BaseModel):
    """Ein erfasster Wert — **mit seiner Frage**, nicht nur mit seinem Schlüssel."""

    key: str
    label: str
    type: str
    value: Any = None
    #: Das Urteil dieses Punktes. ``None`` heisst «hier war nichts zu beurteilen» – ein
    #: Foto belegt, es bewertet nicht.
    ok: Optional[bool] = None


class RecordEntry(BaseModel):
    """Ein Vorgang an einem Modul, an **einer** Einzelinstanz.

    Ein Stück kann dasselbe Modul mehrfach passieren (nach einem «nicht bestanden» wird
    erneut erfasst) – dann stehen hier mehrere Einträge. Zusammengefasst würde die
    Wiederholung die Vergangenheit überschreiben.
    """

    number: str
    at: datetime
    actor: Optional[str] = None
    verification: Optional[str] = None
    #: Der Zustand **nach** dem Vorgang. ``None`` = nichts rückte vor («nicht bestanden»).
    status_after: Optional[str] = None
    #: Der Zustand **vor** dem Vorgang – erst mit ihm ist ablesbar, ob sich etwas änderte.
    status_before: Optional[str] = None
    result: Optional[str] = None
    #: ``False`` heisst: ausserhalb der Ziehung durchgelaufen, ohne Erfassung.
    sampled: bool = True
    #: Nur beim Verbrauch: die Nummer des Stücks, in das hier verbaut wurde.
    into: Optional[str] = None
    values: list[RecordValue] = Field(default_factory=list)


class StepRecord(BaseModel):
    """**Was an diesem Modul passiert ist** – seitenweise, mit ehrlicher Gesamtzahl."""

    entries: list[RecordEntry] = Field(default_factory=list)
    total: int = 0


class HoldNumbers(BaseModel):
    """Die Nummern einer Entscheidungs-Gruppe – Vorauswahl für einen Auftragsentwurf."""

    numbers: list[str] = Field(default_factory=list)
