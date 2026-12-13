"""Kommunikation – was hinein- und was herausgeht (``services/communication``)."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from ..domain import communication as _domain
from .voucher import VoucherUpdate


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
    #: Das Postfach einer eigenen Gesellschaft? Dann ist ``label`` seine Adresse.
    mail: bool = False
    #: Für wen das Postfach steht – die Gesellschaft («INEXXIO GmbH»). Ein Verlauf nennt
    #: damit nie eine nackte Adresse.
    name: Optional[str] = None
    #: ►►► **Gruss und Unterschrift, wie die Mail sie setzt** (Entscheid 12) – für den Entwurf:
    #: der Gruss vorbelegt und änderbar (``MessageIn.closing``), die Unterschrift aus den
    #: Stammdaten (wer schreibt, E-Mail des Postfachs, Telefon der Gesellschaft). ◄◄◄
    closing: Optional[str] = None
    signature: list[str] = []


class MailPreview(BaseModel):
    """Die Mail, wie sie hinausginge (HTML der einen Vorlage) – nichts gespeichert."""
    html: str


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


class LatestOut(BaseModel):
    #: Die jüngste Nachricht (ihre Nummer) – steigt sie, frischt die Oberfläche den Verlauf auf
    #: (geholt haben sie Push oder der Takt).
    latest: int = 0


class MessageVoucher(BaseModel):
    """**Eine Handlung am Beleg, die ein Papier ausgibt** (Offerte, Rechnung, Mahnung …) – sie läuft
    mit der Mail in derselben Anfrage, und die neuen Papiere der Empfänger gehen in diese Mail."""
    order: int = Field(description="Objektnummer des Auftrags.")
    step: int = Field(description="Kennung des Zahlungsmoduls (Prozessschritt) im Auftrag.")
    update: VoucherUpdate = Field(description="Die Handlung, wie an …/steps/{step}/voucher.")


class MessageIn(BaseModel):
    """**Eine neue Nachricht.** Alle Arten haben dieselbe Form; was sie ist, sagen die
    Angaben. Ohne Text braucht sie einen Betreff – das ist «erledigt ohne Antwort» für
    dieses Anliegen."""

    channel: str = Field(description="Der Kanal: " + ", ".join(
        f"'{k}' ({c.label})" for k, c in _domain.CHANNELS.items())
        + f" oder für eine E-Mail das Postfach '{_domain.COMPANY_PREFIX}<Objektnummer der eigenen "
          "Gesellschaft>' – welche es gibt, nennt GET /erp/messages/channels. "
          f"'{_domain.NOTE}' = Wissen an einem Datensatz (`about`), an niemanden (`to` leer), mit "
          "`subject` und `body`: geht nie hinaus und wartet auf keine Antwort.")
    #: Kein ``sender``: geschrieben wird **immer im eigenen Namen** – der Absender ist, wer
    #: angemeldet ist. Ein trotzdem gesendeter Wert wird verworfen.
    to: list[int] = Field(default_factory=list, description="Empfänger: Objektnummern von Personen (nie Firmen).")
    cc: list[int] = Field(default_factory=list, description="In Kopie: Objektnummern von Personen.")
    bcc: list[int] = Field(default_factory=list, description="Blindkopie: Objektnummern von Personen.")
    about: list[int] = Field(default_factory=list, description="«Betrifft»: Objektnummern beliebiger Datensätze (Auftrag, Artikel, Firma …) – dort steht die Nachricht im Verlauf.")
    subject: Optional[str] = Field(None, max_length=255, description="Betreff = das Anliegen (ohne «Re:»). Ohne Text Pflicht.")
    body: str = Field("", max_length=20000, description="Der Text.")
    #: Leer heisst «jetzt»; in der Zukunft ist es eine Erinnerung bzw. später gesendet.
    at: Optional[datetime] = Field(None, description="Zeitpunkt; leer = jetzt, in der Zukunft = Erinnerung bzw. später senden.")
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
    voucher: Optional[MessageVoucher] = Field(None, description="Nur E-Mail ('mail'): eine Handlung am Beleg, die ein Papier ausgibt – die Papiere der Empfänger gehen in diese Mail, ein Papier an eine andere Partei bekommt seine eigene.")
    closing: Optional[str] = Field(None, max_length=80, description="Nur E-Mail: der Gruss am Schluss, wie er im Entwurf steht (vorbelegt aus GET /erp/messages/channels, «closing»); leer = keiner, ohne Angabe der Gruss der Gesellschaft («Beste Grüsse aus <Ort>»). Die Unterschrift darunter kommt aus den Stammdaten.")
    viewers: Optional[list[int]] = Field(None, description="Das Schloss: leer = offen (wie bisher); eine Liste = nur diese Personen (Objektnummern; im ERP sieht nur Personal) sehen die Nachricht, dazu immer der Admin und wer sie schreibt ([] = nur ich). Eine Antwort im Faden einer abgeschlossenen Nachricht erbt deren Schloss.")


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


class ViewersIn(BaseModel):
    """**Das Schloss ändern** – an einem Dokument oder einer Nachricht."""
    viewers: Optional[list[int]] = Field(description="null = offen; eine Liste = nur diese Personen (Objektnummern; im ERP sieht nur Personal), dazu immer der Admin und wer es angelegt hat ([] = nur sie).")
