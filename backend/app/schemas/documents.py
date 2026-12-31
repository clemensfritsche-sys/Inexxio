"""Dokumente – was über die API-Grenze geht (``services/documents``)."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..services.composing import Paper
from .admin import Language
from .common import NamedRef


class DocumentRefOut(BaseModel):
    id: int
    object_id: int
    #: Typ des Datensatzes (``user`` · ``order`` · …) und sein Name.
    type: Optional[str] = None
    label: str
    part: Optional[str] = None
    #: Gesetzt bei einem Pflichtfeld: was auf dem Schloss steht. Dann gibt es kein ×.
    field: Optional[str] = None
    field_label: Optional[str] = None


class SignerState(BaseModel):
    """**Wer unterschreibt – eine Zeile** (``signing.signers``): die Person eines Blocks auf dem
    Papier, ihr Stand und was jetzt geht. Die Oberfläche rechnet nichts nach."""
    object_id: int
    name: str
    #: ``open`` · ``asked`` · ``signed`` · ``declined``
    state: str
    #: Unterschrieben bzw. abgelehnt am.
    at: Optional[datetime] = None
    #: Der Grund einer Ablehnung.
    reason: Optional[str] = None
    #: ``ask`` (eine Mail an sie) · ``sign`` (ich selbst, gleich hier) – leer: nichts zu tun.
    actions: list[str] = []


class DocumentSummary(BaseModel):
    """Eine Zeile im Feed bzw. eine Kachel unten im Datensatz."""
    object_id: int
    art: str
    name: str
    status: str
    source: str
    mime: str
    created_at: datetime
    #: Wo das Gesuchte im gelesenen Text steht (nur bei einer Suche).
    snippet: Optional[str] = None
    #: Welche Pflichtfelder des gefragten Datensatzes es füllt (nur an einem Datensatz).
    fields: list[str] = []
    #: Hinter einem Schloss (``services/viewers``) – nur bestimmte Personen sehen es.
    locked: bool = False
    #: Wer im Schloss steht (Objektnummern; ``None`` = offen) – die Eingabe einer Mail bietet ein
    #: vertrauliches Dokument nur an, wenn jeder Empfänger darin steht (``sending.send_problem``).
    lock: Optional[list[int]] = None
    #: Die Sprache (de, fr, en, it) – leer: Deutsch bzw. unbekannt.
    language: Optional[str] = None


#: Eine Person hinter dem Schloss.
ViewerOut = NamedRef


class PageOut(BaseModel):
    """**Eine Seite eines Dokuments als Text** (``services/pages``)."""
    page: int
    pages: int
    #: Leer = gelesen; sonst warum nicht («noch nicht gelesen»).
    note: str = ""
    text: str = ""


class SignerOut(BaseModel):
    """Eine Person, die unterschreibt – Objektnummer und Name."""
    object_id: int
    name: str


class DocumentDetail(DocumentSummary):
    stamp: Optional[str] = Field(None, description="Was ein Modul über das Dokument sagt, ohne Handlung – an einer "
                                 "Lieferantenrechnung «gebucht | Journal 17» bzw. «noch nicht gebucht – am Auftrag …» "
                                 "(`documents.STAMPS`).")
    file_url: Optional[str] = None
    pdf_url: Optional[str] = Field(None, description="Das Papier als PDF zum Herunterladen – nur bei einem Papier aus unserer Vorlage (``html``).")
    filename: Optional[str] = None
    byte_size: int = 0
    pages: Optional[int] = Field(None, description="Wie viele Seiten das PDF hat – leer, bis der Takt sie gelesen hat.")
    refs: list[DocumentRefOut] = []
    created_by: Optional[str] = None
    deleted_at: Optional[datetime] = None
    deleted_by: Optional[str] = None
    delete_reason: Optional[str] = None
    #: Warum «Löschen» (noch) nicht geht – leer heisst: es geht. ``can`` als Satz.
    delete_problem: Optional[str] = None
    #: **Wer unterschreibt** – je Block auf dem Papier eine Zeile mit Stand und Handlung.
    signers: list[SignerState] = []
    #: Das Dokument, an dem es hängt (abgelöst – etwa durch den Scan, auf dem alle von Hand
    #: unterschrieben haben); dann unterschreibt hier niemand mehr.
    hangs_at: Optional[int] = None
    #: Ist die Datei ein Papier aus unserer Vorlage (Beleg, Verfasstes)? Dann zeigt die
    #: Seite es als HTML in einem abgeschirmten Rahmen.
    html: Optional[str] = None
    #: Ohne KI freigegeben und die Datei ist lesbar: die Seite holt das Lesen nach.
    read_later: bool = False
    #: **Das Schloss** – wer es sehen darf (``None`` = offen); ``may_lock``: darf ich es ändern
    #: (wer es freigegeben hat, und der Admin).
    viewers: Optional[list[ViewerOut]] = None
    may_lock: bool = False
    #: Eine Offerte oder Rechnung, die noch niemand bekam (``services/unsent``) – die Partei, an die sie geht.
    unsent_to: Optional[ViewerOut] = None
    #: Sie hat eine E-Mail – sonst bleibt nur drucken und von Hand übergeben.
    unsent_by_mail: bool = False
    #: «Gültig bis» (E13) – etwa der Nachweis einer Fähigkeit; leer = ohne Ende.
    valid_until: Optional[date] = None
    lead_days: Optional[int] = Field(None, description="So viele Tage vor «gültig bis» erinnert das ERP; leer = 30, am Stück der Vorlauf des Artikels.")
    #: Warum «gültig bis» nicht von Hand änderbar ist (es steht auf dem Papier).
    valid_until_problem: Optional[str] = None
    #: «Übersetzen» geht: im ERP verfasst und selbst keine Übersetzung (``services/translating``).
    may_translate: bool = False
    #: Nicht jedes Personal sieht es (Schloss, oder ein privater Teil wie die Anstellung) – eine Übersetzung bleibt es auch.
    confidential: bool = False


class FieldOut(DocumentDetail):
    """Ein vorhandenes Dokument im Pflichtfeld – dazu, was die KI für das Feld ablas (B44)."""
    values: dict = {}
    why: str = ""


class FiledOut(BaseModel):
    """Die Antwort auf «Freigeben»: das Dokument – und ob es dieselbe Datei schon gab."""
    document: DocumentDetail
    existed: bool = False


class RefIn(BaseModel):
    object_id: int = Field(description="Objektnummer des Datensatzes, an dem das Dokument erscheinen soll.")


class DeleteIn(BaseModel):
    reason: str = Field(min_length=1, max_length=300, description="Warum gelöscht wird – Pflicht, steht im Log.")


class RecordOut(BaseModel):
    """Ein Datensatz zum Referenzieren – «Typ · Name» mit Nummer."""
    object_id: int
    type: str
    label: str


class TargetIn(BaseModel):
    """Ein Pflichtfeld, das die Freigabe gleich mitsetzt (``services/fields``)."""
    object_id: int = Field(description="Objektnummer des Datensatzes mit dem Pflichtfeld.")
    part: Optional[str] = Field(None, description="Teil des Datensatzes, z. B. der Schritt (step:<id>) – wo das Feld sitzt.")
    field: str = Field(description="Schlüssel des Pflichtfelds (z. B. time.proof, staff.notice) – welche es gibt, nennt GET /erp/documents/of/{nummer}.")
    #: Was das Feld zusätzlich braucht (z. B. ``note`` beim Annehmen einer Abweichung).
    extra: dict = Field({}, description="Was das Feld zusätzlich braucht, z. B. {\"note\": …} beim Annehmen einer Abweichung.")


class ProposedRef(BaseModel):
    object_id: int
    label: str
    part: Optional[str] = None
    field: Optional[str] = None


class ProposalOut(BaseModel):
    """Der Vorschlag für einen Entwurf – nichts davon ist gespeichert."""
    art: str = ""
    name: str = ""
    text: str = ""
    keywords: str = ""
    facts: dict = {}
    refs: list[ProposedRef] = []
    why: str = ""
    #: Hat die KI gelesen? Sonst tippt der Mensch Art und Name selbst.
    read: bool = False
    #: Gibt es heute eine KI (Schlüssel, Deckel)?
    ai: bool = False
    #: Warum die KI nicht gelesen hat – ein Satz (``ai.problem``), sonst leer.
    ai_problem: str = ""
    #: Die Felder der gewählten Anforderung, wie abgelesen – das Modul füllt sich daraus vor.
    values: dict = {}
    requirement: Optional[str] = None
    #: «Gültig bis», wie abgelesen – nur bei einem Papier, das man erneuern muss.
    valid_until: Optional[date] = None


class RequirementOut(BaseModel):
    key: str
    label: str
    sentence: str
    fields: list[str]
    object_id: int
    part: Optional[str] = None
    field: str


class TemplateIn(BaseModel):
    """«Aus Vorlage»: welche Gesellschaft, welcher Rechtstext (``agb`` · ``datenschutz``)."""
    company: int = Field(description="Objektnummer der eigenen Gesellschaft.")
    kind: str = Field(description="Welcher Rechtstext: 'agb' oder 'datenschutz'.")


class TurnIn(BaseModel):
    who: str = Field(pattern="^(user|ai)$", description="Wer spricht: 'user' oder 'ai'.")
    text: str = Field(max_length=4000, description="Was gesagt wurde.")


class ReferenceIn(BaseModel):
    """Ein Arbeitszeugnis: wessen und welche Sorte."""
    person: int = Field(description="Objektnummer der Person, für die das Zeugnis ist (9-stellig, Personal "
                                    "mit Anstellung)")
    sort: Literal["full", "interim", "confirmation"] = Field("full", description=(
        "Sorte: «full» Vollzeugnis (Art, Dauer, Leistung, Verhalten) · «interim» Zwischenzeugnis (während "
        "der Anstellung) · «confirmation» Arbeitsbestätigung (nur Art und Dauer, OR 330a Abs. 2)"))


class MachineIn(BaseModel):
    """Ein Papier für die Mappe zur Konformität: für welches Stück und welches."""
    piece: int = Field(description="Objektnummer des Stücks (9-stellig), dessen Mappe die Fakten liefert.")
    kind: Literal["risk", "manual"] = Field(description="«risk» Risikobeurteilung, «manual» Betriebsanleitung.")


class ComposeIn(BaseModel):
    """Eine Runde Verfassen: das Gespräch und der letzte Stand (lebt im Browser) – oder, ohne
    Gespräch, ein **fertiges Papier**, das nur gesetzt wird (ohne KI)."""
    turns: list[TurnIn] = Field(default_factory=list, max_length=100, description=(
        "Das Gespräch bisher, älteste zuerst – die KI schreibt daraus das Papier. Leer, wenn "
        "`current` schon das fertige Papier ist: dann wird es nur gesetzt, Wort für Wort."))
    current: Optional[Paper] = Field(None, description=(
        "Das Papier: Art, Name, Titel, Einleitung, Abschnitte (je Überschrift, Absätze, "
        "Aufzählung), wer unterschreibt (`signers`: je Person ihre Objektnummer `object_id`, dazu "
        "Partei, Firma, Funktion). Beim Gespräch der letzte Stand (leer beim ersten Mal); ohne "
        "Gespräch der fertige Inhalt, z. B. ein ganzer Vertrag."))
    signers: Optional[list[int]] = Field(None, max_length=10, description=(
        "Wer im Entwurf im Feld «Unterschreiben» steht: Objektnummern von Personen – genau sie "
        "bekommen einen Unterschriftsblock; Partei, Firma und Funktion kommen aus `current.signers`. "
        "Weggelassen: es gelten die Objektnummern in `current.signers`. Um die Unterschrift "
        "gebeten wird erst mit «Senden»."))
    refs: list[int] = Field(default_factory=list, max_length=20, description=(
        "Woran das Dokument nach der Freigabe hängt: Objektnummern von Datensätzen (Person, Firma, "
        "Auftrag …). Nur für den Entwurf – gespeichert wird erst mit «Freigeben»."))
    viewers: Optional[list[int]] = Field(None, max_length=20, description=(
        "Vertraulich (das Schloss): Objektnummern der Personen, die es sehen dürfen (auch von aussen – im ERP sieht nur Personal, nach aussen öffnet es nur, wer angemeldet darin steht) – wer "
        "freigibt, steht immer darin; `[]` = nur er. Weggelassen = offen. Nur für den Entwurf."))
    contract: Optional[int] = Field(None, description=(
        "Nur der Admin, für einen Arbeitsvertrag: die Id der Anstellung (Vertrag mit Lohn, aus der "
        "Zeiterfassung der Person) – ihre Fakten und die Pflichtpunkte eines Arbeitsvertrags gehen "
        "als Vorgabe ins Verfassen; Werte kommen nur von dort."))
    reference: Optional[ReferenceIn] = Field(None, description=(
        "Nur der Admin, für ein Arbeitszeugnis (OR 330a): Person und Sorte – ihre Fakten (ohne Lohn, "
        "Absenzen und Grund des Austritts) und die Regeln eines Zeugnisses gehen als Vorgabe ins "
        "Verfassen; Aufgaben und Beurteilung kommen aus dem Gespräch."))
    machine: Optional[MachineIn] = Field(None, description=(
        "Für Risikobeurteilung oder Betriebsanleitung einer Maschine: das Stück und welches Papier – Angaben, Normen und "
        "Dokumente seiner Mappe gehen als Vorgabe ins Verfassen. Eine Norm ausserhalb der Mappe und ein Wert ohne Quelle "
        "werden mit «[prüfen: …]» markiert; so ein Papier kommt nicht in die Mappe."))
    language: Optional[Language] = Field(None, description=(
        "Die Sprache des Papiers: 'de' Deutsch, 'fr' Französisch, 'en' Englisch, 'it' Italienisch. Weggelassen: beim Gespräch die der "
        "Person von aussen, die unterschreibt oder in `refs` steht, sonst Deutsch; ein fertiges Papier (`current` ohne Gespräch) gilt "
        "ohne Angabe als deutsch. Arbeitsvertrag und Arbeitszeugnis sind immer deutsch."))
    translate: Optional[int] = Field(None, ge=100_000_001, le=999_999_999, description=(
        "Ein Dokument übersetzen: die Objektnummer des Originals (im ERP verfasst, 9-stellig), dazu `language`. Der Text kommt aus dem "
        "Original, die Übersetzung nennt seine Nummer, niemand unterschreibt sie; ein Mensch liest und gibt sie frei."))


class ComposeOut(BaseModel):
    """Das Papier dieser Runde – als A4-HTML und als Stand für die nächste Runde."""
    ai: bool = True
    reply: str = ""
    paper: Optional[dict] = None
    html: Optional[str] = None
    art: str = ""
    name: str = ""
    signers: list[SignerOut] = []
    language: Language = Field("de", description="Die Sprache dieses Papiers.")
    differences: list[str] = Field(default_factory=list, description=(
        "Nur bei einer Übersetzung: was beim Nachzählen nicht mit dem Original übereinstimmt (Ziffernfolgen, Abschnitte), je ein Satz."))


class PublicSigner(BaseModel):
    name: str
    signed_at: Optional[datetime] = None
    declined_at: Optional[datetime] = None


class PublicPay(BaseModel):
    """Was der Knopf «Mit Karte bezahlen» zeigt."""
    open: str = Field(description="Was offen ist (Dezimalzahl, Punkt) – der Betrag der Bezahlseite.")
    currency: str = Field(description="Die Währung (ISO 4217).")


class PublicWithdrawal(BaseModel):
    """Der Widerruf eines online geschlossenen Vertrags (Richtlinie 2011/83/EU Art. 11a)."""
    may: bool = Field(description="«Vertrag widerrufen» geht – die Frist läuft.")
    at: Optional[datetime] = Field(None, description="Wann der Widerruf einging – leer: keiner.")
    by: Optional[str] = Field(None, description="Wer widerrief (Name).")
    statement: dict[str, str] = Field(description="Die Erklärung im Wortlaut, je Sprache der Seite (de, fr, en, it).")
    mail_to: str = Field(description="Wohin die Bestätigung geht, verdeckt («a…@example.com»); leer: keine Adresse.")


class PublicOffer(BaseModel):
    """Was ``/dokument`` zu einer Offerte zeigt – die Wörter sagt die Seite in ihrer Sprache."""
    state: str = Field(description="'open' (annehmbar: Knopf «Zahlungspflichtig annehmen»), 'accepted', "
                       "'rejected' (abgelehnt), 'superseded' (eine neuere gilt), 'changed' (die Positionen "
                       "sind seither geändert), 'expired' (abgelaufen) oder 'cancelled' (storniert).")
    number: str = Field(description="Die Nummer der Offerte (Objektnummer ihres Papiers).")
    gross: str = Field(description="Das Total brutto (Dezimalzahl, Punkt).")
    currency: str = Field(description="Die Währung (ISO 4217).")
    valid_until: date = Field(description="Gültig bis.")
    accepted_by: Optional[str] = Field(None, description="Angenommen von (Name) – nur bei 'accepted'.")
    accepted_at: Optional[datetime] = Field(None, description="Angenommen am – nur bei 'accepted'.")
    replaced_by: Optional[str] = Field(None, description="Die neuere Offerte – nur bei 'superseded'.")
    rejected_by: Optional[str] = Field(None, description="Abgelehnt von (Name) – nur bei 'rejected'.")
    rejected_at: Optional[datetime] = Field(None, description="Abgelehnt am – nur bei 'rejected'.")
    staff: Optional[str] = Field(None, description=(
        "Angemeldetes Personal handelt hier nicht für die Kundschaft: der Satz statt der Knöpfe; sonst leer."))
    order: Optional[int] = Field(None, description="Der Auftrag, an dem das Personal es einträgt – nur mit 'staff'.")
    may_reject: bool = Field(False, description="«Offerte ablehnen» geht (offen, abgelaufen oder verändert).")
    reasons: list[str] = Field(default_factory=list, description=(
        "Die Gründe einer Ablehnung (Schlüssel; die Wörter sagt die Seite in ihrer Sprache)."))
    phone: Optional[str] = Field(None, description="Das Telefon der Gesellschaft – für «rufen Sie uns an».")
    withdrawal: Optional[PublicWithdrawal] = Field(None, description=(
        "«Vertrag widerrufen» bzw. der Widerruf – leer, wo es dieses Recht nicht (mehr) gibt."))
    why: Optional[str] = Field(None, description="Warum sie sich nicht annehmen lässt (deutsch, der Satz "
                               "des ERP); leer = annehmbar.")


class PublicDocument(BaseModel):
    """Ein Dokument auf der Seite einer Mail."""
    #: Die Nummer des Dokuments – an ihr handelt man (``…/{token}/{nr}/sign``).
    object_id: int
    art: str
    name: str
    status: str
    mime: str
    html: Optional[str] = None
    pdf_url: Optional[str] = Field(None, description="Das Papier als PDF zum Herunterladen – nur bei einem Papier aus unserer Vorlage (``html``).")
    url: Optional[str] = None
    filename: Optional[str] = None
    signers: list[PublicSigner] = []
    #: ``sign`` · ``decline`` – was der Empfänger jetzt tun kann.
    actions: list[str] = []
    #: Abgelöst: das Dokument, an dem es hängt – hier unterschreibt niemand mehr.
    hangs_at: Optional[int] = None
    pay: Optional[PublicPay] = Field(None, description=(
        "Online mit Karte bezahlen (`POST …/{token}/{nr}/pay` – das Zahlfeld auf der Seite) – nur bei einer Rechnung, wenn der "
        "Zahlungsdienst bereit und mehr als 0.05 offen ist; sonst leer (kein Knopf)."))
    credit_note: Optional[str] = Field(None, description=(
        "Ist die Rechnung ersetzt, der Satz mit der neuen; sonst nur bei einer Rechnung, deren jüngste Gutschrift einen Zahlteil trägt, und mit offenem Rest: stimmt der "
        "Rest noch mit dem Zahlteil der Gutschrift überein «Offen sind noch CHF x (Gutschrift <Nr> vom …). Bitte mit "
        "dem Zahlteil der Gutschrift bezahlen …», sonst nur «Offen sind noch CHF x.»; ohne Zahlteil leer "
        "(``credits.credit_note``)."))
    replaced: bool = Field(False, description="Eine ersetzte Rechnung – die Seite zeigt ihren Zahlteil nicht mehr.")
    offer: Optional[PublicOffer] = Field(None, description=(
        "Nur bei einer Offerte: ihr Zustand – bei 'open' nimmt man sie mit `POST …/{token}/{nr}/accept` "
        "(Name Pflicht) an; sonst leer."))


class PayIn(BaseModel):
    """Mit Karte bezahlen – in welcher Sprache das Zahlfeld spricht."""
    lang: Optional[Literal["de", "fr", "en", "it"]] = Field(None, description=(
        "Die Sprache der Seite (`de` · `fr` · `en` · `it`; leer = Deutsch) – so spricht das Zahlfeld, und "
        "dorthin kommt man nach dem Bezahlen zurück."))


class PayOut(BaseModel):
    """Das Zahlfeld auf unserer Seite (Stripe Embedded Checkout) – damit setzt der Browser es ein."""
    client_secret: str = Field(description="Das Geheimnis dieser einen Bezahlung (Stripe Checkout Session, "
                                           "`ui_mode` `elements`) – nur für das Zahlfeld im Browser.")
    publishable_key: str = Field(description="Der öffentliche Schlüssel des Zahlungsdienstes (kein Geheimnis, "
                                             "steht im Browser jeder Bezahlseite).")


class PayStateOut(BaseModel):
    """Wie die Bezahlung nach der Rückkehr steht – gelesen beim Dienst, nichts gebucht."""
    state: Literal["paid", "pending", "open"] = Field(description=(
        "'paid' (abgeschlossen und bezahlt – gebucht wird über die Meldung des Dienstes), 'pending' "
        "(abgeschlossen, das Geld ist unterwegs), 'open' (nicht abgeschlossen oder abgelaufen)."))


class PublicMail(BaseModel):
    """**Was die Seite eines Links zeigt** – die Dokumente seiner Mail, eins oder mehrere."""
    documents: list[PublicDocument] = []
    #: Wer auf der Seite handelt (Objektnummer): angemeldet die Person selbst, sonst die eine
    #: Person im «An» ohne Cc/Bcc, solange nichts vertraulich ist – zustimmen kann sie nur, wo das
    #: Dokument sie nennt; angemeldet bietet die Seite ihr die hinterlegte Unterschrift an.
    person: Optional[int] = None
    #: Ihr Name – für den Knopf «Als … annehmen».
    person_name: Optional[str] = None
    #: Ein vertrauliches Dokument dieser Mail öffnet sich erst mit der Anmeldung.
    login: bool = False


class SignIn(BaseModel):
    #: Der Zug als PNG (``data:image/png;base64,…``).
    image: str = Field(max_length=600_000)


class MySignature(BaseModel):
    """Meine hinterlegte Unterschrift – ``image`` leer: keine."""
    image: Optional[str] = Field(None, description="Das PNG als ``data:image/png;base64,…``")


class MySignatureIn(BaseModel):
    image: str = Field(max_length=600_000, description=(
        "Die Unterschrift als PNG (``data:image/png;base64,…``), höchstens 400 KB"))


class DeclineIn(BaseModel):
    reason: str = Field(min_length=1, max_length=300)


class ModelDim(BaseModel):
    """Ein Mass aus einem 3D-Modell (``domain/step``) – Werte und Grafik in mm."""
    id: str = Field(description="Die feste Kennung des Masses im CAD")
    kind: str
    label: str = Field(description="So steht das Mass überall, z. B. «Achsabstand 90 ±0.2 mm»")
    value: Optional[float] = None
    lo: Optional[float] = None
    hi: Optional[float] = None
    lines: list[float] = Field(default_factory=list, description="Je 6 Zahlen eine Strecke")
    tris: list[float] = Field(default_factory=list, description="Je 9 Zahlen ein Dreieck")


class ModelOut(BaseModel):
    """Was das ERP aus einem 3D-Modell liest – die Geometrie zeichnet der Browser."""
    product: str = ""
    parts: list[str] = []
    dims: list[ModelDim] = []
    marks: list[ModelDim] = []
