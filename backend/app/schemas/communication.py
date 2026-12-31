"""Kommunikation – was hinein- und was herausgeht (``services/communication``)."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import communication as _domain
from .money import InvoiceIn
from .step import SeenBy


class PersonRef(BaseModel):
    """Eine beteiligte Person – Nummer, Name und ob sie zu **uns** gehört."""

    object_id: int
    name: str = ""
    staff: bool = False
    #: Die Firma, für die sie auftritt («Muster AG») – im Kopf **vor** dem Namen.
    company: Optional[str] = None
    #: Ihre Adresse – nur im Hover; im Kopf steht nie eine E-Mail-Adresse.
    email: Optional[str] = None


class ChannelOut(BaseModel):
    key: str
    label: str
    #: ``email`` · ``phone`` · ``internal`` – bestimmt allein das Symbol.
    kind: str
    outside: bool
    #: Ein Postfach? Dann ist ``label`` seine Adresse.
    mail: bool = False
    #: Das eigene persönliche Postfach – was von dort hinausgeht, sehen nur die Beteiligten.
    personal: bool = False
    #: Für wen das Postfach steht – die Gesellschaft («INEXXIO GmbH»). Ein Verlauf nennt
    #: damit nie eine nackte Adresse.
    name: Optional[str] = None
    #: ►►► **Gruss und Unterschrift, wie die Mail sie setzt** (Entscheid 12) – für den Entwurf:
    #: der Gruss vorbelegt und änderbar (``MessageIn.closing``), die Unterschrift aus den
    #: Stammdaten (wer schreibt, E-Mail des Postfachs, Telefon der Gesellschaft). ◄◄◄
    closing: Optional[str] = None
    signature: list[str] = []


class MailLetterOut(BaseModel):
    """Was der Entwurf einer Mail an diese Personen vorbelegt – in der Sprache der Mail."""
    language: str = Field(description="Sprache von Briefkopf, Knopf, Anrede, Gruss und Fuss: de, fr, en oder it. Sprechen die "
                                      "Personen im «An» verschiedene Sprachen, Deutsch.")
    hello: str = Field(description="Das Wort der Anrede («Guten Tag»).")
    closing: str = Field(description="Der Gruss der Gesellschaft («Beste Grüsse aus <Ort>»).")


class MailPreview(BaseModel):
    """Die Mail, wie sie hinausginge (HTML der einen Vorlage) – nichts gespeichert."""
    html: str


class MailWriteIn(BaseModel):
    """Den Text einer Mail von der KI entwerfen lassen – nichts wird gespeichert."""
    person: int = Field(description="Objektnummer der Person, an die die Mail geht.")
    subject: str = Field("", max_length=300, description="Der Betreff, wie er in der Eingabe steht.")
    text: str = Field("", max_length=20_000, description="Was schon getippt ist – Stichworte genügen.")
    reply: str = Field("", max_length=20_000, description="Der Text der Mail, auf die geantwortet wird.")
    about: list[int] = Field(default_factory=list, max_length=20, description="Objektnummern der Datensätze, die sie betrifft.")


class MailWriteOut(BaseModel):
    """Der Entwurf – der Mensch liest, ändert und sendet."""
    text: str


class Attachment(BaseModel):
    name: str
    size: int = 0
    #: Liegt die Datei bei uns (ein Bild aus dem Anfrage-Formular), ihre Adresse – sonst
    #: liegt sie in Gmail. Geöffnet wird beides gleich: ``GET …/messages/{id}/attachments/{i}``
    #: in den Entwurf eines Dokuments.
    url: Optional[str] = None
    mime: Optional[str] = None
    #: Ist der Anhang schon ein Dokument (beim Freigeben aus dieser Mail gemerkt,
    #: ``communication.filed``), seine Nummer und «Art · Name» – die Mail zeigt dann das Dokument.
    document_object_id: Optional[int] = None
    document_name: Optional[str] = None


class MailboxOut(BaseModel):
    """Ein Postfach – das einer eigenen Gesellschaft oder das eigene des Betrachters."""

    channel: str
    address: str
    connected: bool
    #: Warum der Abgleich nicht geht (z. B. «Verbindung abgelaufen») – leer = in Ordnung.
    problem: Optional[str] = None
    may_connect: bool = False
    #: Darf ich hier die übrigen Mails lesen (``GET …/mailboxes/{channel}/rest``)? Das eigene, oder als Admin info@.
    may_read: bool = False


class LatestOut(BaseModel):
    #: Die jüngste Nachricht (ihre Nummer) – steigt sie, frischt die Oberfläche den Verlauf auf
    #: (geholt haben sie Push oder der Takt).
    latest: int = 0


class MessageIn(BaseModel):
    """**Eine neue Nachricht.** Alle Arten haben dieselbe Form; was sie ist, sagen die
    Angaben. Ohne Text braucht sie einen Betreff – das ist «erledigt ohne Antwort» für
    dieses Anliegen."""

    channel: str = Field(description="Der Kanal: " + ", ".join(
        f"'{k}' ({c.label})" for k, c in _domain.CHANNELS.items())
        + f" oder für eine E-Mail das Postfach '{_domain.COMPANY_PREFIX}<Objektnummer der eigenen "
          "Gesellschaft>' – oder von der eigenen Adresse der Person "
          f"'{_domain.PERSON_PREFIX}<ihre Objektnummer>' (dann sehen die Mail nur die Beteiligten; Papiere und "
          "Rundschreiben gehen immer von der Gesellschaft aus) – welche es gibt, nennt GET /erp/messages/channels. "
          f"'{_domain.NOTE}' = Wissen an einem Datensatz (`about`), an niemanden (`to` leer), mit "
          "`body` (ein `subject` ist freiwillig): geht nie hinaus und wartet auf keine Antwort.")
    #: Kein ``sender``: geschrieben wird **immer im eigenen Namen** – der Absender ist, wer
    #: angemeldet ist. Ein trotzdem gesendeter Wert wird verworfen.
    to: list[int] = Field(default_factory=list, description="Empfänger: Objektnummern von Personen (nie Firmen).")
    cc: list[int] = Field(default_factory=list, description="In Kopie: Objektnummern von Personen.")
    bcc: list[int] = Field(default_factory=list, description="Blindkopie: Objektnummern von Personen.")
    about: list[int] = Field(default_factory=list, description="«Betrifft»: Objektnummern beliebiger Datensätze (Auftrag, Artikel, Firma …) – dort steht die Nachricht im Verlauf.")
    subject: Optional[str] = Field(None, max_length=255, description="Betreff = das Anliegen (ohne «Re:»). Pflicht, ausser bei einer Notiz.")
    body: str = Field("", max_length=20000, description="Der Text. Bei einer E-Mail in der Sprache des Papiers, das sie trägt, sonst in der der Person (`language` im Datensatz): Kopf, Anrede und Gruss stehen in ihr. "
                      "Ein Absatz, der nur «[Bild: Heiri Steiner und Clemens Fritsche]» sagt, zeigt in der E-Mail dieses Bild; «[Kachel: Heukran]», «[Kachel: Fahrmischer]» oder «[Kachel: Hallenkran]» zeigt ein Bild mit Knopf auf die Website.")
    #: Leer heisst «jetzt»; in der Zukunft ist es eine Erinnerung bzw. später gesendet.
    at: Optional[datetime] = Field(None, description="Zeitpunkt; leer = jetzt, in der Zukunft = Erinnerung bzw. später senden. Eine interne Erinnerung ohne Empfänger geht an die Person, die sie setzt.")
    #: **Nur bei einem Gespräch** (``live``): «wurde angerufen» – dann ist der Kontakt im
    #: «An» der Absender und ich der Empfänger. Ein Anruf hält fest, was passiert ist; wer
    #: ihn erfasst hat, steht weiterhin in ``created_by``. Bei jedem anderen Kanal 400.
    incoming: bool = Field(False, description="Nur bei einem Anruf: true = wir wurden angerufen.")
    #: ►►► **Die Versandart** (``domain.DELIVERIES``) – nur bei einer E-Mail. ◄◄◄ ``mail``:
    #: wie gewohnt (An/Cc sehen einander, Bcc bleibt Bcc). ``circular`` (Rundschreiben):
    #: jede Person im «An» bekommt ihre eigene Mail mit Anrede, niemand sieht die anderen.
    #: ``newsletter``: ebenso, aber nur an Angemeldete und mit Abmeldelink.
    delivery: Literal["mail", "circular", "newsletter"] = Field("mail", description="Nur E-Mail: 'mail' (alle sehen einander), 'circular' (jede Person einzeln mit Anrede), 'newsletter' (einzeln, nur Angemeldete).")
    #: ►►► **Das Schloss** (``services/viewers``) – wer die Nachricht sehen darf. ◄◄◄
    documents: list[int] = Field(default_factory=list, max_length=20, description="Nur E-Mail ('mail'): Objektnummern von Dokumenten, die die Mail hinausträgt – sie stehen als «Betrifft» an ihr, die Mail bekommt ihren Link. Ein vertrauliches nur, wenn jeder Empfänger in seinem Schloss steht.")
    invoice: Optional[InvoiceIn] = Field(None, description="Nur E-Mail ('mail'): «Freigeben und senden» – das Papier dieses Auftrags (`paper`: Rechnung, Offerte, Anzahlungs- oder Teilrechnung) wird mit der Mail gestellt (Nummer, Papier, bei Rechnungen das Geldereignis) und geht als Dokument hinaus; der Auftrag steht als «Betrifft» an der Mail. In der Vorschau der Mail nur das Papier ohne Nummer.")
    closing: Optional[str] = Field(None, max_length=80, description="Nur E-Mail: der Gruss am Schluss, wie er im Entwurf steht (vorbelegt aus GET /erp/messages/letter, «closing»); leer = keiner, ohne Angabe der Gruss der Gesellschaft («Beste Grüsse aus <Ort>») in der Sprache der Empfängerin. Die Unterschrift darunter kommt aus den Stammdaten.")
    viewers: Optional[list[int]] = Field(None, description="Das Schloss: leer = offen (wie bisher); eine Liste = nur diese Personen (Objektnummern; im ERP sieht nur Personal) sehen die Nachricht, dazu immer der Admin und wer sie schreibt ([] = nur ich). Eine Antwort im Faden einer abgeschlossenen Nachricht erbt deren Schloss.")
    answers: Optional[int] = Field(None, description="Worauf diese Nachricht antwortet: die `id` einer Nachricht aus dem Verlauf (auch bei «Erledigt ohne Antwort»). Ohne eigenes Schloss trägt sie deren Schloss. Leer = keine Antwort auf eine bestimmte Nachricht.")


class MessageOut(BaseModel):
    id: int
    channel: ChannelOut
    sender: PersonRef
    to: list[PersonRef] = []
    cc: list[PersonRef] = []
    bcc: list[PersonRef] = []
    about: list[PersonRef] = []
    subject: Optional[str] = None
    body: str = ""
    #: Die Signatur einer Mail, abgetrennt vom Text (``domain.split_signature``) – die
    #: Oberfläche klappt sie ein. Leer = keine erkannt.
    signature: Optional[str] = None
    #: Das Zitat einer abgeholten Mail – was darunter stand (bei einer Weiterleitung die
    #: eigentliche Sache); die Oberfläche zeigt es zugeklappt.
    quote: Optional[str] = None
    at: datetime
    #: **Das Anliegen** – der Betreff ohne «Re:»/«AW:» (``domain.title``). Gleiches
    #: Anliegen, gleiche Farbe; eine Antwort erledigt alle offenen davon.
    topic: str = ""
    #: Der Betreff einer Antwort auf DIESE Nachricht – fest, «Re: » davor wie Gmail.
    reply_subject: str = ""
    #: «Allen antworten»: Absender, An und Cc dieser Nachricht (``communication.reply_all``).
    #: Die Oberfläche belegt damit vor; nur der Absender lässt sich nicht entfernen.
    reply_all: list[PersonRef] = []
    #: Von uns geschrieben (rechts) ↔ von aussen (links).
    ours: bool
    #: An uns gerichtet und noch ohne Antwort, Zeitpunkt erreicht.
    open: bool = False
    overdue: bool = False
    #: Der Zeitpunkt liegt in der Zukunft («geplant»).
    planned: bool = False
    #: Eine Anfrage der Website, aus der noch kein Auftrag wurde – «Offerte erstellen» (``services/wishes``).
    offer: bool = False
    #: Eine Mail von uns, die noch nicht hinaus ist (geplant oder Versand gescheitert).
    pending: bool = False
    #: **Nicht gesendet** – Gmail wies sie wiederholt ab, der Versand gab auf
    #: (``communication.failed``); «Neu senden» gibt sie wieder zum Versand.
    failed: bool = False
    #: **Nicht zugestellt** – sie ging hinaus, ein Rückläufer kam zurück (``communication.undelivered``):
    #: an wen und der Grund des empfangenden Servers; ``None`` = kein Rückläufer.
    undelivered: Optional[str] = None
    #: Anhänge – nur Name und Grösse; die Datei liegt in Gmail.
    attachments: list[Attachment] = []
    #: ►►► **Persönlich** – nur diese Personen sehen sie, auch kein weiterer Admin (``None``: alle). ◄◄◄
    #: ``may_open``: darf ich sie für alle öffnen?
    personal: Optional[list[PersonRef]] = None
    may_open: bool = False
    #: Darf ich sie aus dem ERP nehmen («Gehört nicht ins ERP»)?
    may_dismiss: bool = False
    #: Das Haus (info@) stand im «An» einer Mail, die hereinkam.
    to_house: bool = False
    #: Aus welchem Postfach eine Antwort hinausgeht: war das Haus beteiligt, aus seinem, sonst aus meinem.
    reply_channel: Optional[str] = None
    #: Dieses Gespräch lief bisher für alle sichtbar – diese Mail kam nur an mich.
    house_before: bool = False
    #: Erledigt durch eine persönliche Antwort, die ich nicht sehe: von wem.
    answered_apart: Optional[str] = None
    #: Lässt sich die Mail zeigen, wie sie kam (``GET …/{id}/original``)?
    original: bool = False
    #: Wo die Mail in Gmail steht (nur für eine abgeglichene bzw. gesendete).
    gmail_url: Optional[str] = None
    #: Die Versandart (``mail`` · ``circular`` · ``newsletter``) und, bei den beiden
    #: letzten, an wie viele Personen sie ging. Im Verlauf steht ein Rundschreiben einmal.
    delivery: str = "mail"
    recipients: int = 0
    #: **Das Schloss** – wer sie sehen darf (``None`` = offen); ``may_lock``: darf ich es ändern
    #: (wer sie geschrieben hat, und der Admin).
    viewers: Optional[list[PersonRef]] = None
    may_lock: bool = False
    #: Darf ich diese Notiz zurücknehmen (``communication.retract_problem``)?
    may_retract: bool = False


class MessageHit(BaseModel):
    """**Eine Fundstelle der Suche in Nachrichten und Notizen** – der Datensatz, an dem sie steht, und die Stelle."""
    message_id: int
    #: Der Datensatz, in dessen Verlauf sie steht (seine Nummer, Art und Name).
    object_id: int
    type: str
    name: str
    at: datetime
    subject: Optional[str] = None
    snippet: str = ""
    #: Persönlich (nur diese Personen) und vertraulich (das Schloss) – das Zeichen vor der Zeile; ``None``: für alle.
    personal: Optional[list[SeenBy]] = None
    viewers: Optional[list[SeenBy]] = None


class OpenIn(BaseModel):
    """**«Für alle öffnen»** – an einer persönlichen Mail."""
    whole: bool = Field(False, description="true = das ganze Gespräch: jede persönliche Mail desselben Betreffs mit denselben Personen von aussen; false = nur diese Mail.")


class DismissIn(BaseModel):
    """**«Gehört nicht ins ERP»** – die Mail verschwindet hier, in Gmail bleibt sie."""
    never: bool = Field(False, description="true = von diesem Absender kommt künftig keine Mail mehr herein.")


class ViewersIn(BaseModel):
    """**Das Schloss ändern** – an einem Dokument oder einer Nachricht."""
    viewers: Optional[list[int]] = Field(description="null = offen; eine Liste = nur diese Personen (Objektnummern; im ERP sieht nur Personal), dazu immer der Admin und wer es angelegt hat ([] = nur sie).")


class RestMail(BaseModel):
    """Eine Zeile unter «Übrige Mails» – sie steht nur in Gmail, nicht im ERP."""
    id: str
    sender: str = ""
    address: str = ""
    subject: str = ""
    at: Optional[datetime] = None
    snippet: str = ""


class RestPage(BaseModel):
    mails: list[RestMail] = []
    #: Weiter hinten gibt es mehr – so geht die nächste Seite.
    next: Optional[str] = None


class RestLink(BaseModel):
    """Ein Knopf oder Link einer Mail – mit der Domain, zu der er führt."""
    text: str
    url: str
    host: str


class RestDetail(RestMail):
    """**Eine übrige Mail, geöffnet** – gelesen aus Gmail, nichts davon wird gespeichert."""
    to: str = ""
    body: str = ""
    links: list[RestLink] = []
    #: Codes zum Kopieren («482913»).
    codes: list[str] = []
    attachments: list[Attachment] = []
    #: Liegt sie im Spam? Dann steht nur Text da, ohne Links.
    spam: bool = False
    #: Was über den Absender entschieden ist: ``true`` immer ins ERP, ``false`` nie, ``null`` nichts.
    keep: Optional[bool] = None


class RestTakeIn(BaseModel):
    always: bool = Field(False, description="true = von diesem Absender künftig immer ins ERP.")


class RestSenderIn(BaseModel):
    address: str = Field(min_length=3, max_length=255, description="Die genaue Adresse des Absenders.", examples=["buchhaltung@lieferant.example"])
    keep: Optional[bool] = Field(None, description="true = künftig immer ins ERP, false = nie, leer = es gilt wieder die gewöhnliche Regel.")


class RestTaken(BaseModel):
    """Wo die geholte Mail jetzt steht: ihre Nummer und der Datensatz ihres Absenders."""
    message_id: int
    object_id: int


class OriginalOut(BaseModel):
    """Die Mail, wie sie kam – nur in einem Rahmen zu zeigen, der kein Skript ausführt und nichts nachlädt."""
    html: str = Field("", description="Die gestaltete Fassung; leer = es gibt keine, oder die Mail liegt im Spam.")
    subject: str = Field("", description="Der Betreff, wie er kam.")
    sender: str = Field("", description="Der Name, den der Absender sich gab.")
    address: str = Field("", description="Die Adresse, von der die Mail kam.")
    to: str = Field("", description="An wen sie ging, wie im Kopf der Mail.")
    at: datetime = Field(description="Wann sie ankam.")
    spam: bool = Field(False, description="true = sie liegt im Spam, dann ohne gestaltete Fassung.")
    outside: int = Field(0, description="So viele Bilder liegen draussen und sind nicht geladen.")
    missing: int = Field(0, description="So viele Bilder liessen sich nicht laden.")
