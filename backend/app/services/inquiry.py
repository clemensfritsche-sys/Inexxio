"""►►► **Eine Anfrage der Website ist eine Nachricht im ERP** (CRM Schritt 3). ◄◄◄

Kein eigener Posteingang, keine zweite Liste: die Anfrage landet dort, wo jede andere
Nachricht landet – im Verlauf der anfragenden Person, **offen**, mit der Zahl am Symbol im
Feed. Drei Regeln, und jede steht schon woanders:

* **Welche Gesellschaft?** Dieselbe, die die Website dem Besucher zeigt
  (``sites.company_for_country`` – Land ≻ Region ≻ Betreiber). Ihr Postfach ist der Kanal.
* **Wer fragt?** Die Person zu dieser E-Mail – angelegt, wenn es sie nicht gibt
  (``people.ensure``, dieselbe Stelle wie bei einer eingehenden Mail; ein Telefon aus dem
  Formular nur bei einer neuen Person).
* **Die Bestätigung beantwortet nichts.** Sie geht über das Postfach der Gesellschaft
  hinaus und steht im Verlauf – aber unter **eigenem Betreff** (``confirmSubject`` ≠
  ``SUBJECT``): sie ist ein anderes Anliegen, die Anfrage bleibt offen, bis ein Mensch
  antwortet. Sonst hebelte die Bestätigung das 2-Stunden-Ziel aus.

**Die Anfrage ist gespeichert, bevor irgendetwas hinausgeht**: scheitert danach die
Bestätigung, bleibt sie als «muss noch hinaus» stehen und geht beim nächsten Abgleich.
"""

import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock
from . import phone as tel
from ..domain import communication as dc
from ..domain.number import grouped
from ..models import Message
from . import attachments, auto_mail, mail_layout, mailbox, objects, outbox, people, sites
from .communication import write

#: Das Vokabular der Website (``website/src/config``, generiert von
#: ``website/scripts/export-erp.mjs`` – die CI prüft, dass es aktuell ist). EINE Stelle liest
#: es; der Endpunkt (``routers/contact``) nimmt es von hier.
VOCAB: dict = json.loads(
    (Path(__file__).resolve().parent.parent / "assets" / "website_contact.json").read_text("utf-8")
)
#: ►►► Der Betreff jeder Anfrage – immer «Anfrage» (auch im mailto-Ausweg). ◄◄◄ Was jemand
#: schreibt, gehört nicht in den Betreff. Offen bleibt sie je Person, bis wir antworten
#: (``communication._ANSWERED`` fragt Betreff UND Person); die Bestätigung trägt bewusst einen
#: anderen Betreff (``confirmSubject``) – ein gleicher erledigte die Anfrage, bevor ein Mensch
#: sie gelesen hat.
SUBJECT: str = VOCAB["subject"]
#: Die Beschriftungen der Felder – dieselben wie im Formular und im mailto-Ausweg.
LABELS: dict[str, str] = dict(VOCAB["labels"])


#: Was das Formular prüft – dieselben Grenzen und Wörter wie im Browser.
MSG: dict[str, str] = VOCAB["messages"]
LIMITS: dict[str, int] = VOCAB["limits"]
PHOTOS: dict = VOCAB["photos"]
#: Derselbe Ausdruck wie im Browser (``website/src/config/inquiry.mjs`` → ``patterns``); die
#: E-Mail-Regel ist ``people.is_email``.
PHONE_RE = re.compile(VOCAB["patterns"]["phone"])
SOURCE_RE = re.compile(r"^/[a-z0-9/_-]{0,80}$")

#: Die Sprachen der Website (``website/src/config/languages.mjs``): Deutsch und je eine Übersetzung
#: der Wörter des Servers in ``VOCAB["languages"]`` (WEBSITE_PLAN Entscheid 136).
LANGS: tuple[str, ...] = ("de", *VOCAB.get("languages", {}))
#: Was der Server in einer Sprache sagt – je Bereich das Deutsche, darüber die Übersetzung.
WORD_PARTS = ("pages", "messages", "server", "mail", "letter", "newsletter")


def hello(name: str, lang: str = "de") -> str:
    """Die Anrede einer Mail in der Sprache – auf Deutsch die eine des ERP (``communication.greeting``)."""
    if lang_of(lang) == "de":
        return dc.greeting(name)
    return f"{words(lang)['server']['hello']} {name}".strip()


def lang_of(raw: object) -> str:
    """Die Sprache der Seite, von der etwas kam (``?lang=``) – Unbekanntes ist Deutsch."""
    return raw if isinstance(raw, str) and raw in LANGS else "de"


def words(lang: str) -> dict:
    """Die Wörter des Servers in einer Sprache: Meldungen, Antwortseiten, Bestätigung, Newsletter
    (mit dem Wortlaut der Einwilligung) und die Seiten der Website, auf die er führt."""
    over = VOCAB.get("languages", {}).get(lang_of(lang), {})
    return {part: {**VOCAB[part], **over.get(part, {})} for part in WORD_PARTS}
FIELDS = ("message", "name", "company", "phone", "email")


@dataclass
class Photo:
    filename: str
    data: bytes


@dataclass
class Inquiry:
    """►► Die EINE Form einer Anfrage – vom Formular bis zur Nachricht. ◄◄"""
    name: str
    email: str
    message: str
    phone: str = ""
    company: str = ""
    source: str = "/kontakt"
    photos: list[Photo] = field(default_factory=list)
    #: Das Häkchen «Post von INEXXIO» – eine Bitte, noch keine Anmeldung: angemeldet
    #: ist erst, wer in der Eingangsbestätigung klickt (Double Opt-in).
    newsletter: bool = False
    #: Der Platz im Verkauf, den die Wahl trifft (``services/sales``) – daraus der Richtpreis von heute.
    place: str = ""
    #: Das Teil, von dessen Seite die Anfrage kommt (Artikelnummer).
    part: Optional[int] = None
    #: Das Gerät, dessen Schild gescannt war: «Nummer-Code», wie es die Seite schickt.
    device: str = ""
    #: Was gewählt war, als Schlüssel (``messages.wish``) – daraus wird der Entwurf der Offerte (``services/wishes``).
    wish: dict = field(default_factory=dict)
    #: Die Sprache der Seite – in ihr antworten Meldungen und Bestätigung (``words``).
    lang: str = "de"
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    received_at: datetime = field(default_factory=lambda: clock.utcnow())

    @property
    def values(self) -> dict[str, str]:
        """Die Felder des Formulars, wie es sie nennt."""
        return {name: getattr(self, name) for name in FIELDS}


# ─── Einlesen und Prüfen (rein: Text und Bytes hinein, Anfrage und Fehler hinaus) ─────────

def clean(raw: object, multiline: bool = False) -> str:
    """Text bereinigen: Steuerzeichen weg, Zeilenenden vereinheitlicht, einzeilige Felder
    ohne Umbruch (sie landen im Betreff einer E-Mail)."""
    text = raw if isinstance(raw, str) else ""
    text = dc.without_controls(text.replace("\r\n", "\n").replace("\r", "\n"))
    if not multiline:
        text = " ".join(text.split())
    return text.strip()


#: ►►► **Die Produkte mit Wahl** (``website/src/config/products.mjs``, generiert). ◄◄◄ Der Browser schickt nur Schlüssel
#: (``product``, ``choice_<Frage>``); die Wörter setzt der Server, auf Deutsch, was immer die Sprache der Seite ist.
PRODUCTS: dict = json.loads(
    (Path(__file__).resolve().parent.parent / "assets" / "website_products.json").read_text("utf-8")
)
UNSURE = "unsure"


def read_choice(form: dict[str, object]) -> tuple[str, str, dict]:
    """Was jemand zusammengestellt hat: die Zeilen für die Nachricht, der Platz im Verkauf und die Schlüssel (``wish``). Alles leer, solange
    nichts gewählt ist. Unbekanntes fällt still weg – daran scheitert nie eine Anfrage."""
    product = PRODUCTS["products"].get(clean(form.get("product")))
    if product is None:
        return "", "", {}
    lines, place, custom, chosen = [], "", False, {}
    for question in product["questions"]:
        given = clean(form.get(f"choice_{question['id']}"))
        option = next((o for o in question["options"] if o["id"] == given), None)
        if option is None and given != UNSURE:
            continue
        lines.append(f"{question['short']}: {option['title'] if option else PRODUCTS['unsure']}")
        chosen[question["id"]] = given
        place = (option or {}).get("place", place)
        custom = custom or bool((option or {}).get("custom"))
    if not lines:
        return "", "", {}
    return "\n".join([product["name"], *lines]), ("" if custom else place), {"product": clean(form.get("product")), "choice": chosen}


def with_price(db: Session, inq: Inquiry) -> None:
    """Den Richtpreis, den die Website zu dieser Wahl zeigt, in die Nachricht – so steht er auch morgen noch da; dazu das
    Gerät, wenn Nummer und Code vom Schild zusammenpassen. Die Anfrage steht dann im Verlauf dieses Stücks."""
    from . import device, sales
    unit = device.match_ref(db, inq.device) if inq.device else None
    if unit is not None:
        inq.wish["device"] = unit.object_id
        inq.message += f"\nGerät: {objects.obj_nr(unit.object_id)} {device.name_of(db, unit, 'de')}"
    part = sales.part(db, inq.part) if inq.part else None
    if part:
        price = f"CHF {grouped(part.price)}" if part.price is not None else "auf Anfrage"
        if part.price is not None:
            inq.wish["price"] = str(part.price)
        inq.message += f"\n{part.name}\nPreis auf der Website: {price}"
    span = sales.spans(db).get(inq.place) if inq.place else None
    if span:
        inq.message += f"\nRichtpreis auf der Website: CHF {grouped(span.low.quantize(Decimal(1)))} bis {grouped(span.high.quantize(Decimal(1)))}"


def _check_fields(values: dict[str, str], errors: dict[str, str], msg: dict[str, str] = MSG) -> None:
    for name, limit in LIMITS.items():
        if name in values and len(values[name]) > limit:
            errors.setdefault(name, msg["tooLong"].replace("{max}", str(limit)))
    if not values["message"]:
        errors.setdefault("message", msg["message"])
    if not values["name"]:
        errors.setdefault("name", msg["name"])
    phone, email = values["phone"], values["email"]
    # Die E-Mail ist Pflicht: über sie wird die Person gefunden (oder angelegt), und
    # dorthin gehen Bestätigung und Antwort. Das Telefon ist freiwillig.
    if not email:
        errors.setdefault("email", msg["emailMissing"])
    if phone and not PHONE_RE.match(phone):
        errors.setdefault("phone", msg["phone"])
    if email and not people.is_email(email):
        errors.setdefault("email", msg["email"])


def mb(n: int) -> str:
    return f"{n / 1024 / 1024:.1f} MB".replace(".", ",")


def _photos(files: list[tuple[str, bytes]], errors: dict[str, str], msg: dict[str, str] = MSG) -> list[Photo]:
    """Die Fotos (Name, Bytes) – Anzahl, Endung und Gesamtgrösse wie im Browser."""
    if len(files) > int(PHOTOS["max"]):
        errors["photos"] = msg["photosCount"].replace("{max}", str(PHOTOS["max"])).replace("{count}", str(len(files)))
        return []
    photos: list[Photo] = []
    for given, data in files:
        name = Path(given or "foto").name
        ext = Path(name).suffix.lower()
        if ext not in PHOTOS["extensions"]:
            errors["photos"] = msg["photosType"].replace("{name}", name[:80])
            return []
        safe = re.sub(r"[^\w.\-]+", "_", name)[-80:] or f"foto{ext}"
        photos.append(Photo(filename=safe, data=data))
    total = sum(len(p.data) for p in photos)
    if total > int(PHOTOS["maxTotalBytes"]):
        errors["photos"] = msg["photosSize"].replace("{size}", mb(total)).replace("{max}", mb(int(PHOTOS["maxTotalBytes"])))
        return []
    return photos


def read(form: dict[str, object], files: list[tuple[str, bytes]],
         lang: str = "de") -> tuple[Inquiry, dict[str, str]]:
    """►► Das Formular als Anfrage – und was daran fehlt (Feld → Satz in der Sprache der Seite;
    leer = gut). ◄◄"""
    lang = lang_of(lang)
    msg = words(lang)["messages"]
    errors: dict[str, str] = {}
    values = {name: clean(form.get(name), multiline=(name == "message")) for name in FIELDS}
    _check_fields(values, errors, msg)
    choice, place, wish = read_choice(form)
    nr = clean(form.get("part"))
    part = int(nr) if re.fullmatch(r"[1-9][0-9]{8}", nr) else None
    if part:                # Name und Preis kommen aus dem ERP dazu (``with_price``), die Nummer steht in jedem Fall da
        choice, wish = f"Teil: Artikel {objects.obj_nr(part)}", {"part": part}
    if choice:              # die Wahl IST das Anliegen – der Text dazu ist freiwillig
        if not values["message"]:
            errors.pop("message", None)
        values["message"] = "\n\n".join(x for x in (values["message"], choice) if x)
    ref = clean(form.get("device"))[:20]
    if ref and not values["message"] and not choice:      # vom Schild aus: das Gerät genügt als Anliegen
        errors.pop("message", None)
        values["message"] = "Bitte melden Sie sich."
    photos = _photos(files, errors, msg)
    source = clean(form.get("source")).lower()
    inq = Inquiry(name=values["name"], email=values["email"].lower(), message=values["message"],
                  phone=tel.tidy(values["phone"]) or "", company=values["company"],
                  source=source if SOURCE_RE.match(source) else "/kontakt",
                  photos=photos, newsletter=bool(clean(form.get("newsletter"))), place=place, part=part,
                  device=ref, wish=wish, lang=lang)
    return inq, errors


def company_for(db: Session, country: Optional[str]):
    """Die eigene Gesellschaft, an die diese Anfrage geht – wie auf der Website."""
    firm = sites.company_for_country(db, country)          # fällt selbst auf den Betreiber
    if firm is None or not firm.object_id:
        raise RuntimeError("Es gibt keine eigene Gesellschaft, die Anfragen entgegennimmt.")
    return firm


def _body(inq: Inquiry) -> str:
    facts = [(LABELS["company"], inq.company), (LABELS["phone"], inq.phone),
             (VOCAB["sourceLabel"], inq.source)]
    lines = [f"{label}: {value}" for label, value in facts if value]
    return inq.message.strip() + ("\n\n" + "\n".join(lines) if lines else "")


def store_photos(db: Session, inq: Inquiry) -> list[dict]:
    """Die Fotos in den Korb – als Angaben einer Nachricht. Ein Foto, das sich nicht lesen
    lässt, wirft (``attachments.store_image``: 400/413)."""
    files = []
    for p in inq.photos:
        att = attachments.store_image(db, p.data, p.filename)
        files.append({"name": p.filename, "size": len(p.data), "mime": att.mime,
                      "url": attachments.public_url(att)})
    return files


def record(db: Session, inq: Inquiry, country: Optional[str], *,
           files: Optional[list[dict]] = None, firm=None) -> Message:
    """Die Anfrage festhalten – gespeichert mit der Anfrage, bevor irgendetwas hinausgeht
    (die Bestätigung geht erst danach, ``mailbox.send_after``). ``files``/``firm`` setzt
    «Kein Spam» (``services/spam.release``): die Fotos liegen schon im Korb, die Gesellschaft
    steht fest.

    Ein Foto, das sich nicht lesen lässt, wirft (``attachments.store_image``: 400/413);
    dann ist nichts gespeichert, und der Aufrufer sagt es am Feld."""
    firm = firm or company_for(db, country)
    person = people.ensure(db, inq.email, inq.name, inq.phone, language=inq.lang).object_id
    files = store_photos(db, inq) if files is None else files
    msg = Message(sender_object_id=person, channel=dc.company(firm.object_id),
                  subject=SUBJECT, body=_body(inq), at=clock.utcnow(),
                  created_by=None, attachments=files or None, inbound=True, wish=inq.wish)
    write(db, msg, {"to": [], "cc": [], "bcc": [], "about": [inq.wish["device"]] if inq.wish.get("device") else []})
    db.flush()
    return msg


def confirm(db: Session, inquiry: Message, inq: Inquiry, words: dict[str, str]) -> bool:
    """Die Bestätigung an die anfragende Person – über das Postfach der Gesellschaft, als
    Nachricht im Verlauf, unter eigenem Betreff (sie erledigt die Anfrage nicht). Ohne
    verbundenes Postfach gibt es keine (``False``): eine Bestätigung, die nie hinausgeht,
    stünde als Lüge im Verlauf. Höchstens eine je Adresse und Tag (``auto_mail``).

    **Gebaut an EINER Stelle** (``outbox.deliver``): der Verlauf ist der Inhalt der
    Mail, Wort für Wort. Unterschrieben vom Unternehmen – geschrieben hat sie niemand.

    **Darin der Newsletter** (``newsletter.offer``): nur mit Häkchen, als Bitte um
    Bestätigung – ohne Häkchen keine Einladung, nie an Angemeldete."""
    from .newsletter import offer
    if mailbox.usable(db, inquiry.channel) is None or not auto_mail.allow(db, "inquiry", inq.email):
        return False
    more = mail_layout.Extra(call=words["urgent"])
    more.action = offer(db, inquiry.sender_object_id, inq.newsletter, inq.lang)
    outbox.deliver(db, channel=inquiry.channel, to=[inquiry.sender_object_id],
                   subject=words["confirmSubject"], lead=lead(words, inq.lang, inq.name),
                   extra=more, lang=inq.lang)
    return True


#: ►►► **Ein Name, der wie ein Name aussieht** – nur dann steht er in der Anrede. ◄◄◄ Das Formular
#: kann jeder mit einer fremden Adresse ausfüllen; ins Namensfeld gehört dann kein beliebiger Text
#: (Link, Werbung, Satz), den wir in unserem Namen an diese Adresse schicken. Buchstaben,
#: Bindestrich und Apostroph, höchstens vier Wörter und 40 Zeichen.
NAME_WORDS, NAME_MAX = 4, 40
_NAME = re.compile(r"^[^\W\d_]+(?:['’-][^\W\d_]+)*$")


def salutation_name(name: str) -> str:
    """Der Name für die Anrede – oder leer, wenn er nicht wie ein Name aussieht."""
    parts = (name or "").split()
    if not parts or len(parts) > NAME_WORDS or len(" ".join(parts)) > NAME_MAX:
        return ""
    return " ".join(parts) if all(_NAME.match(p) for p in parts) else ""


def lead(words: dict[str, str], lang: str = "de", name: str = "") -> str:
    """Der Anfang der Bestätigung – mit dem Namen aus dem Formular nur, wenn er wie ein Name
    aussieht (``salutation_name``)."""
    return f"{hello(salutation_name(name), lang).strip()}\n\n{words['confirmIntro']}"
