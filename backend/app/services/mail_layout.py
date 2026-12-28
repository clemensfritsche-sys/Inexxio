"""►►► **Ein Brief – jeder Absender** (die eine Mail-Vorlage des Hauses). ◄◄◄

Jede Mail, die das ERP hinausschickt – von Hand geschrieben oder automatisch –, ist
dieselbe Hülle: **Kopf** (Überschrift, Logos) · **Inhalt** · **Unterschrift**
· **Fuss**. Nur der Inhalt wechselt. Gestaltet im Artefakt «INEXXIO E-Mail-Design».

►►► **Was im ERP steht, ist was hinausging – Wort für Wort.** ◄◄◄ ``compose`` baut aus
EINER Angabe (Text + Bausteine) alle drei Fassungen: den **Verlauf** (``Mail.body``, so
steht die Nachricht im ERP), den **Text** der Mail und ihr **HTML**. Eine zweite Stelle,
die den Inhalt zusammensetzt, wäre die, an der beide auseinanderlaufen – genau das ist
passiert: die Vorlage strich «Danke für Ihre Nachricht …» als vermeintliche Grussformel,
der Verlauf zeigte ihn. **Die Vorlage nimmt darum nie etwas weg**; steht schon ein Gruss
da, lässt sie nur ihren eigenen weg.

Die übrigen Regeln:

* **Die Überschrift ist der Betreff** – ohne «Re:» (``dc.title``).
* **Unterschrieben wird mit dem Menschen, im Namen des Unternehmens** – EIN Unterzeichner
  (``as_signer``) für jede Mail; eine automatische Mail unterschreibt das Unternehmen. Das
  **Bild gehört zur Adresse** (U98): aus dem persönlichen Postfach das Foto der Person
  (``services/portrait``), sonst das Zeichen des Hauses (``SIGNET``). Telefon
  und E-Mail sind die der Gesellschaft – keine Funktion, keine Direktnummer, nie «Ihr Team».
* **Wie ein Brief** (Inhaber 28.11.2026, Artefakt «Mail-Layout INEXXIO»): der Gruss («Beste
  Grüsse aus <Ort>») gehört zum Text – gleiche Schrift, gleiche Farbe –, gleich darunter die
  **Unterschrift** (ohne Strich, Inhaber 07.12.2026): das Bild in der Schräge,
  daneben Name, die E-Mail des Postfachs und die Telefonnummer, je eine Zeile.
* **Der Kopf ist eine Zeile** (Inhaber 28.12.2026): links die Überschrift (= Betreff), rechts EIN Bild mit
  INEXXIO, «ehemals HS Steiner» und den Tätigkeiten. Keine Linie darunter.
* **Leicht** (Richtung E): eine weisse Karte mit 4 px Radius und Haarlinie auf hellem Grau,
  kein Kasten im Kasten.
* **Fusszeile unter der Karte**, mittig: Gesellschaft, Anschrift, E-Mail, Website – leise, grau.
* **Neben der Unterschrift ein Bild** (``letter.promo`` in ``website/src/config/inquiry.mjs``), gleich hoch und
  gleich schräg wie das Zeichen: der Titel steht **im Bild** (``make-assets.mjs --mail``, je Sprache) – Gmail kehrt
  im dunklen Modus die Schriftfarben um, Bilder nicht; Outlook am Computer zeigt kein Hintergrundbild. Das
  ganze Bild ist der Link; Satz und Adresse stehen in der Textfassung.
* **Zwei nebeneinander, am Handy untereinander** – ohne Weiche im Stil (``_pair``).
* **Der Absendername folgt daraus**: «Lea Muster | INEXXIO» bzw. «INEXXIO».
* **Links öffnen ein neues Fenster** (``target="_blank"``).
* **Eine Spalte, mittig, 600 px.** Wo der Client den dunklen Modus meldet (Apple Mail,
  Outlook), tragen dieselben Elemente die dunkle Palette (``_DARK``); Gmail kehrt selbst um und
  lässt Bilder stehen – darum sind Logos und Übergabe Bilder. Die Karte trägt eine Haarlinie,
  damit man sie überall sieht.

Das HTML ist **E-Mail-HTML** – Tabellen, Stile am Element, keine Webschrift, die man
braucht, Bilder als PNG. Daneben steht immer derselbe Inhalt als Text.
"""

import re
from dataclasses import dataclass, field
from html import escape, unescape
from typing import Any, Optional
from urllib.parse import quote, urlparse

from ..core.config import get_settings
from ..domain import communication as dc
from ..domain import tongue
from ..domain.tongue import say
from ..domain.words import joined

BRAND = "INEXXIO"
#: ►► **Die Logos neben dem Betreff sind EIN Bild** (Inhaber 28.12.2026): INEXXIO, ein Strich, «ehemals» und
#: HS Steiner, darunter Kranbau | Fahrzeugbau | Service, je Sprache der Mail – erzeugt von ``website/scripts/make-assets.mjs --mail``. **Weiss und deckend**:
#: Gmail kehrt im dunklen Modus die Farben um, Bilder nicht – dort steht es als weisses Schild in der Schräge des
#: Zeichens, die Logos bleiben lesbar. Links und rechts 20 px (``HEAD_EDGE``) für die Schräge; der Rand der Karte ist
#: darum so viel schmaler, und die Logos enden auf der Kante des Textes.
#: ◄◄ Ältere Bilder (``briefkopf``, ``logo``, ``kopf``, ``ehemals``, ``unterzeile``, ``nachfolge``)
#: bleiben im Ordner liegen: frühere Mails zeigen sie.
#: ►► **Neue Fassung = neuer Name** (Prüfsumme im Namen): Mailprogramme halten ein Bild an
#: derselben Adresse bis zu 8 Tage – ein korrigiertes Bild käme sonst nicht an (07.12.2026). ◄◄
HEAD = {"de": "/mail/logos-de-a716eaec.png", "fr": "/mail/logos-fr-298b9b6e.png",
        "en": "/mail/logos-en-836ff3a9.png", "it": "/mail/logos-it-4170d4ae.png"}
HEAD_W, HEAD_H, HEAD_EDGE = 254, 65, 20
#: Was unter Betreff und Logos frei bleibt – bei beiden gleich, sonst stünde der Betreff nicht in der Mitte der Logos.
HEAD_GAP = 10
#: ►► **Das Bild der Unterschrift – EIN Bild für jede Mail** (Inhaber 10.12.2026): das Zeichen von
#: INEXXIO weiss auf Rot in der Schräge, durchsichtiger Grund – kein Profilbild, nichts zu rechnen,
#: in jedem Modus gleich (``make-assets.mjs --mail``). **So hoch wie der Text daneben** (drei Zeilen
#: à 20 px: vom oberen Rand der ersten bis zur Grundlinie der letzten ≈ 50 px), mittig gestellt.
#: ◄◄ Ältere Mails fragen ``/api/v1/mail/portrait/…`` – sie bekommen dieses Bild
#: (``routers/communication``); ältere Fassungen bleiben im Ordner liegen.
SIGNET = "/mail/signet-9cd4a0f9.gif"
SIGNET_SIZE = 50
FONT = "Inter, Arial, Helvetica, sans-serif"
DISPLAY = f"'Inter Tight',{FONT}"
#: Farben aus dem Design System (``colors_and_type.css``): Ink = Grau-950, Text = Grau-700,
#: leise = Grau-600, Haarlinie = Grau-200.
INK, TEXT_2, TEXT_3, LINE = "#0A0A0B", "#44464A", "#5E6064", "#E3E4E7"
#: Der Grund um die Karte – Grau-100; der Strich der Fusszeile Grau-300.
GROUND, RULE = "#EEEFF1", "#D0D2D6"


@dataclass
class Firm:
    """Wer schreibt – die eigene Gesellschaft hinter dem Postfach."""
    name: str
    address: list[str] = field(default_factory=list)
    phone: str = ""             # zur Anzeige («+41 79 000 00 00»)
    tel: str = ""               # zum Wählen («+41790000000»)
    email: str = ""
    city: str = ""              # der Ort im Gruss («Beste Grüsse aus Tuttwil»)


@dataclass
class Signer:
    """Der Mensch, der geschrieben hat."""
    name: str
    #: Die Adresse seines Fotos – leer: das Zeichen des Hauses steht da.
    photo: str = ""


def as_signer(person: Any, photo: str = "") -> Signer:
    """►►► **Der Unterzeichner – EINE Stelle** für jede Mail (Postfach, Beleg, Dokument):
    der Name der Person. Wer überhaupt unterschreibt (Mensch oder Unternehmen),
    entscheidet der Absender; wie er unterschreibt, steht nur hier. ``photo`` nur, wenn sie aus ihrem
    eigenen Postfach schreibt (``outbox.signer``)."""
    return Signer(name=getattr(person, "display_name", None) or "", photo=photo)


@dataclass
class Action:
    """Der eine Klick, um den eine Mail bittet (Newsletter bestätigen) – ein Knopf, und
    in der Textfassung die Adresse dahinter."""
    title: str
    text: str
    label: str
    url: str
    #: Leise unter dem Knopf («Waren Sie das nicht? …»).
    note: str = ""


@dataclass
class Extra:
    """Was eine automatische Mail zusätzlich trägt (die Eingangsbestätigung)."""
    #: Satz vor der Telefonnummer der Gesellschaft («Eilt es? Dann rufen Sie uns an:»).
    call: str = ""
    action: Optional[Action] = None
    #: ►►► **Der Gruss, wie ihn der Mensch im Entwurf stehen liess** (Entscheid 12, Senden U20):
    #: ``None`` = der Gruss der Vorlage («Beste Grüsse aus <Ort>», ``closing``), ``""`` = keiner. ◄◄◄
    closing: Optional[str] = None


@dataclass
class Mail:
    """Die drei Fassungen derselben Mail – gebaut an einer Stelle."""
    body: str       # so steht sie im Verlauf des ERP
    text: str       # Textfassung der Mail
    html: str       # HTML-Fassung der Mail


def firm_of(company: Any, mailbox_address: str) -> Firm:
    """Die Gesellschaft, wie sie in Unterschrift und Fuss steht."""
    from . import address
    from . import phone as tel
    from .sites import legal_name
    if company is None:
        return Firm(name=BRAND, email=mailbox_address)
    e164 = tel.e164(company.phone, company.country) or ""
    return Firm(name=legal_name(company), address=address.lines(address.of_company(company)),
                phone=tel.display(company.phone, e164) or "", tel=e164,
                email=mailbox_address or company.email or "",
                city=(company.city or "").strip())


def letter(lang: str = "de") -> dict:
    """Die Wörter des Briefs in einer Sprache: Gruss und Streifen (``website/src/config/inquiry.mjs``)."""
    from .inquiry import words
    return words(lang)["letter"]


def closing(firm: Firm, lang: str = "de") -> str:
    """Der Gruss vor der Unterschrift – mit dem Ort der Gesellschaft, sonst ohne."""
    w = letter(lang)
    return w["greeting"].replace("{city}", firm.city) if firm.city else w["greetingPlain"]


def sender_name(signer: Optional[Signer]) -> str:
    """Der Name im «Von» – der Mensch und die Marke, oder nur die Marke."""
    return joined([signer.name, BRAND]) if signer else BRAND


def _paragraphs(body: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", body or "") if p.strip()]


def preheader(lead: str) -> str:
    """►► **Die Vorschau im Posteingang ist der erste richtige Satz** (Inhaber 28.12.2026), nicht die Anrede: eine kurze
    erste Zeile ohne Satzende zählt nicht, wenn danach etwas kommt. ◄◄"""
    pars = [p.split("\n") for p in _paragraphs(lead)]
    if pars and len(pars[0][0].strip()) <= 60 and pars[0][0].strip()[-1] not in ".?:":
        pars = [p for p in (pars[0][1:], *pars[1:]) if p] or pars
    return " ".join(" ".join(pars[0]).split())[:140] if pars else ""


def greeted(body: str) -> bool:
    """Steht am Schluss schon ein Gruss? Dann setzt die Vorlage keinen zweiten."""
    lines = [ln.strip() for ln in (body or "").split("\n") if ln.strip()]
    return any(dc.is_greeting(ln) for ln in lines[-3:])


def greeting_of(firm: Firm, body: str, extra: Optional["Extra"], lang: str = "de") -> str:
    """►► **Der Gruss vor der Unterschrift – EINE Stelle**: wie der Mensch ihn im Entwurf liess
    (``Extra.closing``), sonst der der Vorlage – ausser der Text grüsst schon selbst. ◄◄"""
    if extra is not None and extra.closing is not None:
        return extra.closing.strip()
    return "" if greeted(body) else closing(firm, lang)


# ---------------------------------------------------------------------------
# Die eine Zusammensetzung
# ---------------------------------------------------------------------------

@dataclass
class Unsubscribe:
    """Der Abmeldelink eines Newsletters – im Fuss, nie im Inhalt."""
    text: str       # «Sie erhalten … weil Sie sich angemeldet haben.»
    label: str      # «Abmelden»
    url: str


def compose(subject: str, lead: str, firm: Firm, signer: Optional[Signer], *,
            extra: Optional[Extra] = None, unsubscribe: Optional[Unsubscribe] = None,
            lang: str = "de") -> Mail:
    """Aus EINER Angabe alle drei Fassungen – der Verlauf ist der Inhalt der Mail."""
    body = _content_text(lead, extra, firm)
    return Mail(body=body, text=text(subject, body, firm, signer, unsubscribe, lang, extra),
                html=_html(subject, lead, firm, signer, extra, unsubscribe, lang))


def _content_text(lead: str, extra: Optional[Extra], firm: Firm) -> str:
    parts = ["\n\n".join(_paragraphs(lead))]
    if extra and extra.call and firm.phone:
        parts.append(f"{extra.call} {firm.phone}")
    if extra and extra.action:
        a = extra.action
        parts.append("\n".join(x for x in (a.title, a.text, f"{a.label}: {a.url}", a.note) if x))
    return "\n\n".join(p for p in parts if p)


def signature_lines(firm: Firm, signer: Optional[Signer]) -> list[str]:
    """Wer unterschreibt: Name, Telefon, E-Mail des Postfachs – so steht es unter dem Gruss
    (auch im Entwurf der Eingabe, ``communication.channels``)."""
    return [signer.name if signer else firm.name, *(x for x in (firm.phone, firm.email) if x)]


def _signature_lines(firm: Firm, signer: Optional[Signer], body: str,
                     lang: str = "de", extra: Optional[Extra] = None) -> list[str]:
    """Gruss, dann wer unterschreibt."""
    hello = greeting_of(firm, body, extra, lang)
    return [*([hello, ""] if hello else []), *signature_lines(firm, signer)]


#: Der Trenner der Fusszeile – ein feiner senkrechter Strich wie auf dem Papier (``a4.SEP``), kein
#: Punkt (Inhaber 20.12.2026); als Zeichen, weil Mailprogramme Rahmen an Inline-Elementen verwerfen.
FOOT_SEP = f'&nbsp;<span class="ix-sep" style="color:{RULE}">|</span>&nbsp;'


def _footer_parts(firm: Firm) -> list[str]:
    """Die Fusszeile unter der Karte: Gesellschaft, Anschrift, Website (die E-Mail steht in der Unterschrift)."""
    return [x for x in (firm.name, ", ".join(firm.address), _host()) if x]


def _host() -> str:
    base = get_settings().frontend_base_url.rstrip("/")
    return urlparse(base).netloc or base


def _promo_text(lang: str) -> list[str]:
    p = letter(lang)["promo"]
    base = get_settings().frontend_base_url.rstrip("/")
    return [f"{p['kicker']}: {p['title']}", p["text"], f"{p['label']}: {base}{p['href']}"]


def text(subject: str, body: str, firm: Firm, signer: Optional[Signer],
         unsubscribe: Optional[Unsubscribe] = None, lang: str = "de",
         extra: Optional[Extra] = None) -> str:
    off = [f"{unsubscribe.text} {unsubscribe.label}: {unsubscribe.url}"] if unsubscribe else []
    return "\n".join([dc.title(subject), "", body, "", *_signature_lines(firm, signer, body, lang, extra),
                      "", "—", *_promo_text(lang), "", " | ".join(_footer_parts(firm)),
                      *off]).strip() + "\n"


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

#: Abstand zwischen den Blöcken und Rand der Karte – wie im Artefakt.
GAP, PAD = 16, 40
#: ►► **Ecken wie überall** (`--r` im Token-Blatt, Inhaber 23.12.2026; fest, weil Mail keine Tokens kennt): Karte und Knopf 4 px. ◄◄
CARD_R, BTN_R = 4, 4
#: Ein Link öffnet ein neues Fenster.
NEW = ' target="_blank" rel="noopener"'


#: ►► Drei Grössen, wie Googles eigene Mails (Inhaber 10.12.2026): Überschrift 18 (neben den
#: Logos, Inhaber 28.12.2026), alles andere
#: 14 – Text, Gruss, Knopf, Unterschrift; das ist die Grösse einer gewöhnlichen Mail in Gmail –,
#: Fusszeile 12. ◄◄
TITLE_SIZE = 18
TEXT_SIZE = 14
SMALL = 12


def _p(content: str, size: int = TEXT_SIZE, color: str = INK, extra: str = "",
       cls: str = "ix-ink") -> str:
    return (f'<p class="{cls}" style="margin:0 0 {GAP}px;font-family:{FONT};font-size:{size}px;'
            f'line-height:{round(size * 1.6)}px;color:{color};{extra}">{content}</p>')


def _rich(par: str) -> str:
    """Ein Absatz: maskiert, Zeilenumbrüche bleiben, Adressen werden Links."""
    out = escape(par).replace("\n", "<br>")
    return re.sub(r"https?://[^\s<]+", _linked, out)


#: Was am Ende einer Adresse zum Satz gehört, nicht zu ihr – maskiert, wie ``escape`` es schreibt.
_AFTER_URL = re.compile(r"(?:[.,:!?»“”’]|(?<!&amp);|&(?:quot|#x27|gt|lt);)$")


def _linked(m: "re.Match[str]") -> str:
    """Eine Adresse als Link – ohne das Satzzeichen dahinter («… inexxio.com/agb).»)."""
    url = m.group(0)
    while (end := _AFTER_URL.search(url)) or (url.endswith(")") and url.count(")") > url.count("(")):
        url = url[:end.start()] if end else url[:-1]
    return f'<a class="ix-ink" href="{url}"{NEW} style="color:{INK}">{url}</a>{m.group(0)[len(url):]}'


def _label(t: str) -> str:
    return (f'<p class="ix-t3" style="margin:0 0 10px;font-family:{FONT};font-size:12px;'
            f'line-height:16px;font-weight:600;letter-spacing:0.08em;text-transform:uppercase;'
            f'color:{TEXT_3}">{escape(t)}</p>') if t else ""


def _call(text: str, firm: Firm) -> str:
    if not (text and firm.phone):
        return ""
    link = (f'<a class="ix-ink" href="tel:{escape(firm.tel or firm.phone)}" style="color:{INK};'
            f'font-weight:600;text-decoration:none;white-space:nowrap">{escape(firm.phone)}</a>')
    return _p(f"{escape(text)} {link}")


def _action(a: Optional[Action]) -> str:
    """Ein Knopf in der Farbe der Schrift – der eine laute Punkt der Mail, ohne Kasten."""
    if a is None:
        return ""
    text = _p(escape(a.text), size=14, extra="margin:0 0 16px") if a.text else ""
    # Outlook am Computer kennt den Innenabstand eines Links nicht: dort trägt ihn die Zelle (``mso-padding-alt``).
    button = (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin-top:6px"><tr>'
              f'<td class="ix-btn" style="mso-padding-alt:10px 20px;border-radius:{BTN_R}px;background:{INK}">'
              f'<a class="ix-btn" href="{escape(a.url)}"{NEW} style="display:inline-block;'
              f'padding:10px 20px;font-family:{FONT};font-size:{TEXT_SIZE}px;font-weight:600;'
              f'line-height:20px;color:#FFFFFF;text-decoration:none;border-radius:{BTN_R}px">'
              f'{escape(a.label)}</a></td></tr></table>')
    # ►► Keine sichtbare Adresse unter dem Knopf (Inhaber 10.12.2026: sie wirkt wie von einer
    # Maschine) – der Knopf geht in jedem Mailprogramm, die Textfassung trägt die Adresse. ◄◄
    small = (f'margin:12px 0 0;font-family:{FONT};font-size:{SMALL}px;line-height:18px;'
             f'color:{TEXT_3}')
    note = (f'<p class="ix-t3" style="{small}">'
            f'{escape(a.note)}</p>' if a.note else "")
    # Kein Kasten darum (Richtung E «Leicht»): der Knopf ist laut genug.
    return _label(a.title) + f'<div style="margin:0 0 {GAP + 10}px">{text}{button}{note}</div>'


def _extra(x: Optional[Extra], firm: Firm) -> str:
    if x is None:
        return ""
    return _call(x.call, firm) + _action(x.action)


def _avatar(signer: Optional[Signer]) -> str:
    """Das Bild neben der Unterschrift – das Foto der Person oder das Zeichen; die Form steckt im Bild."""
    photo = signer.photo if signer else ""
    src = escape(photo or get_settings().frontend_base_url.rstrip("/") + SIGNET)
    alt = "" if photo else "INEXXIO"        # der Name steht daneben
    w = SIGNET_SIZE
    return (f'<img src="{src}" width="{w}" height="{w}" alt="{alt}" style="display:block;'
            f'width:{w}px;height:{w}px;border:0">')


def _pair(left: str, left_w: int, right: str, right_w: int, *, right_first: bool = False,
          valign: str = "top") -> str:
    """►► **Zwei nebeneinander, am Handy untereinander** – ohne Media Query, die nicht jedes Programm liest: zwei
    Blöcke mit fester Höchstbreite, der zweite rutscht darunter, sobald beide nicht mehr passen. ``right_first``: dann
    steht der rechte oben (``dir`` dreht nur die Reihenfolge). ``valign``: wie sie nebeneinander stehen. Outlook am Computer bekommt eine feste Tabelle. ◄◄"""
    turn = ' dir="rtl"' if right_first else ""
    cells = [(left, left_w), (right, right_w)][::-1 if right_first else 1]
    blocks = "<!--[if mso]></td><![endif]-->".join(
        f'<!--[if mso]><td width="{w}" valign="{valign}"><![endif]-->'
        f'<div dir="ltr" style="display:inline-block;width:100%;max-width:{w}px;vertical-align:{valign};text-align:left">'
        f'{part}</div>' for part, w in cells)
    return (f'<div{turn} style="font-size:0;text-align:left">'
            f'<!--[if mso]><table role="presentation"{turn} width="{left_w + right_w}" cellpadding="0" cellspacing="0"><tr>'
            f'<![endif]-->{blocks}<!--[if mso]></td></tr></table><![endif]--></div>')


def _signature(firm: Firm, signer: Optional[Signer], body: str, lang: str = "de",
               extra: Optional[Extra] = None) -> str:
    """►►► **Wie ein Brief** – der Gruss gehört zum Text (gleiche Schrift, gleiche Farbe), dann
    gleich darunter, ohne Strich (Inhaber 07.12.2026), das Bild und daneben Name,
    Telefon, E-Mail des Postfachs; rechts das Bild der Übergabe (Inhaber 28.12.2026). ◄◄◄"""
    link = f'class="ix-t2" style="color:{TEXT_2};text-decoration:none"'
    lines = [f'<div class="ix-ink" style="font-weight:600;'
             f'color:{INK}">{escape(signer.name if signer else firm.name)}</div>']
    if firm.phone:
        lines.append(f'<div><a {link} href="tel:{escape(firm.tel or firm.phone)}">'
                     f'{escape(firm.phone)}</a></div>')
    if firm.email:
        lines.append(f'<div><a {link} href="mailto:{escape(firm.email)}">{escape(firm.email)}</a></div>')
    pic = (f'<td width="{SIGNET_SIZE}" valign="middle" style="width:{SIGNET_SIZE}px;'
           f'padding:0 14px 0 0">{_avatar(signer)}</td>')
    who = (f'<table role="presentation" cellpadding="0" cellspacing="0"><tr>{pic}'
           f'<td class="ix-t2" valign="middle" style="font-family:{FONT};font-size:{TEXT_SIZE}px;'
           f'line-height:20px;color:{TEXT_2}">{"".join(lines)}</td></tr></table>')
    hello = greeting_of(firm, body, extra, lang)
    greeting = _p(escape(hello), extra="margin-bottom:12px") if hello else ""
    return greeting + _pair(who, INNER - PROMO_W, _promo(lang), PROMO_W)


#: Die Breite des Inhalts in der Karte (600 px, Haarlinie, Rand).
INNER = 600 - 2 - 2 * PAD
#: Das Bild neben der Unterschrift, dreifach gerechnet – so hoch wie das Zeichen (``SIGNET_SIZE``).
PROMO_W, PROMO_H = 250, 50


def _promo(lang: str = "de") -> str:
    """►►► **Das Bild neben der Unterschrift – die eine kleine Werbefläche der Mail.** ◄◄◄ Der Titel steht im
    Bild (``letter.promo.src`` mit ``{lang}``), er steht auch im ``alt``; das ganze Bild ist der Link. Oben 5 px: es
    beginnt auf der Höhe des Zeichens, das in drei Zeilen à 20 px mittig steht."""
    p = letter(lang)["promo"]
    base = get_settings().frontend_base_url.rstrip("/")
    src = base + p["src"].replace("{lang}", lang)
    return (f'<table role="presentation" cellpadding="0" cellspacing="0"><tr><td class="ix-side" style="padding:5px 0;'
            f'font-family:{FONT};font-size:{SMALL}px;line-height:16px"><a class="ix-t3" href="{escape(base + p["href"])}"{NEW} '
            f'style="display:block;color:{TEXT_3};text-decoration:none"><img src="{escape(src)}" width="{PROMO_W}" '
            f'height="{PROMO_H}" alt="{escape(p["title"])}" style="display:block;width:{PROMO_W}px;height:{PROMO_H}px;'
            f'border:0;overflow:hidden"></a></td></tr></table>')


#: Der dunkle Modus – dort, wo der Client ihn meldet (Apple Mail, Outlook, iOS). Gmail
#: liest ihn nicht und kehrt die Farben selbst um; darum hängt nichts an einer Fläche.
_DARK_BG, _DARK_CARD, _DARK_LINE = "#111111", "#1F1F1F", "#3A3936"
_DARK = ('<style>:root{color-scheme:light dark;supported-color-schemes:light dark}'
         '@media (max-width:620px){.ix-pad{padding-left:24px!important;'
         'padding-right:24px!important}.ix-top{padding-right:0!important}'
         f'.ix-logos{{margin:0 0 10px -{HEAD_EDGE}px!important}}.ix-h1{{padding-bottom:18px!important}}.ix-side{{padding-top:16px!important}}}}'
         # Sehr schmal (320 px): der Rand gibt nach, sonst wäre das Bild der Übergabe 4 px zu breit.
         '@media (max-width:350px){.ix-pad{padding-left:20px!important;padding-right:20px!important}'
         '.ix-top{padding-right:0!important}}'
         # Die Fusszeile bricht vor der Website um: kein loser Strich am Ende der Zeile.
         '@media (max-width:480px){.ix-wide{display:none!important}.ix-host{display:block!important}}'
         '@media (prefers-color-scheme:dark){'
         f'body,.ix-bg{{background:{_DARK_BG}!important}}.ix-card{{background:{_DARK_CARD}!important}}'
         '.ix-ink{color:#EDEBE7!important}.ix-t2{color:#C4C0BA!important}'
         '.ix-t3{color:#9C978F!important}'
         f'.ix-sep{{color:{_DARK_LINE}!important}}'
         f'.ix-line{{border-color:{_DARK_LINE}!important}}.ix-fill{{background:{_DARK_LINE}!important}}'
         '.ix-ok{background:#46B176!important}.ix-ring{border-color:#EDEBE7!important}'
         '.ix-btn{background:#EDEBE7!important;color:#111111!important}}</style>')


#: Outlook am Computer fiele ohne Inter auf Times zurück.
_MSO = ('<!--[if mso]><style>table,td,div,p,a,h1,span{font-family:Arial,sans-serif!important}</style><![endif]-->')


def head_alt(lang: str) -> str:
    """Was die Logos sagen – wo ein Programm keine Bilder zeigt."""
    with tongue.speaking(lang):
        return say("INEXXIO – Kranbau | Fahrzeugbau | Service – ehemals HS Steiner")


def _head(subject: str, base: str, lang: str) -> str:
    """►► **Der Kopf ist eine Zeile** (Inhaber 28.12.2026): links der Betreff, rechts leicht die Logos, der Betreff
    auf ihrer Mitte, ob eine oder zwei Zeilen – am Handy die Logos darüber. Ein Klick auf sie führt auf die Website (Inhaber 10.12.2026). ◄◄"""
    title = (f'<h1 class="ix-ink ix-h1" style="margin:0;padding:0 0 {HEAD_GAP}px;font-family:{DISPLAY};'
             f'font-size:{TITLE_SIZE}px;line-height:26px;font-weight:700;letter-spacing:-0.025em;'
             f'color:{INK}">{escape(dc.title(subject))}</h1>')
    logos = (f'<a class="ix-t3" href="{escape(base)}"{NEW} style="display:block;font-family:{FONT};font-size:{SMALL}px;'
             f'line-height:16px;color:{TEXT_3};text-decoration:none"><img class="ix-logos" src="{base}{HEAD[tongue.of(lang)]}" '
             f'width="{HEAD_W}" height="{HEAD_H}" alt="{escape(head_alt(lang))}" style="display:block;'
             f'width:{HEAD_W}px;height:{HEAD_H}px;margin:0 0 {HEAD_GAP}px;border:0"></a>')
    return (f'<tr><td class="ix-pad ix-top" style="padding:24px {PAD - HEAD_EDGE}px 0 {PAD}px">'
            f'{_pair(title, INNER + HEAD_EDGE - HEAD_W, logos, HEAD_W, right_first=True, valign="middle")}</td></tr>')


def _footer(firm: Firm, unsubscribe: Optional[Unsubscribe] = None) -> str:
    """Die leise Zeile unter der Karte, mittig – Gesellschaft, Anschrift, Website (am Handy auf eigener Zeile); beim
    Newsletter darunter der Abmeldelink. Selbst verlinkt und grau, damit kein Mailprogramm die
    Anschrift zum blauen Link macht."""
    link = f'class="ix-t3" style="color:{TEXT_3};text-decoration:none"'
    base = get_settings().frontend_base_url.rstrip("/")
    where = ", ".join(firm.address)
    maps = "https://www.google.com/maps/search/?api=1&query=" + quote(f"{firm.name}, {where}")
    parts = [escape(firm.name),
             *([f'<a {link} href="{escape(maps)}"{NEW}>{escape(where)}</a>'] if where else [])]
    host = (f'<span class="ix-wide">{FOOT_SEP}</span>'
            f'<a {link.replace("ix-t3", "ix-t3 ix-host")} href="{escape(base)}"{NEW}>{escape(_host())}</a>')
    off = (f'<br>{escape(unsubscribe.text)} <a class="ix-t3" href="{escape(unsubscribe.url)}"{NEW} '
           f'style="color:{TEXT_3};text-decoration:underline">{escape(unsubscribe.label)}</a>'
           if unsubscribe else "")
    return (f'<tr><td class="ix-pad ix-t3" align="center" style="padding:18px {PAD}px 0;'
            f'font-family:{FONT};font-size:12px;line-height:18px;color:{TEXT_3};text-align:center">'
            f'{FOOT_SEP.join(parts)}{host}{off}</td></tr>')


_LANG = re.compile(r'<html lang="(\w+)"')


def language_of(html: Optional[str]) -> str:
    """Die Sprache einer gebauten Mail – sie steht in ihr selbst (``<html lang>``)."""
    found = _LANG.search(html or "")
    return tongue.of(found.group(1) if found else None)


_CLOSING = re.compile(r"<!--/inhalt-->(?:<p [^>]*>(.*?)</p>)?", re.S)


def closing_of(html: Optional[str]) -> Optional[str]:
    """Der Gruss einer gebauten Mail, wie er in ihr steht – ``""``: keiner; ``None``: keine gebaute Mail."""
    found = _CLOSING.search(html or "")
    return unescape(found.group(1) or "") if found else None


def _html(subject: str, lead: str, firm: Firm, signer: Optional[Signer],
          extra: Optional[Extra], unsubscribe: Optional[Unsubscribe] = None,
          lang: str = "de") -> str:
    """Eine weisse Karte, 600 px, mittig auf hellem Grau: der Kopf (Betreff, Logos), Inhalt und Gruss,
    die Unterschrift mit dem Bild daneben; darunter die Fusszeile."""
    base = get_settings().frontend_base_url.rstrip("/")
    pars = _paragraphs(lead)
    pre = escape(preheader(lead))
    content = "".join(_p(_rich(p)) for p in pars) + _extra(extra, firm)
    body = (f'<tr><td class="ix-pad" style="padding:0 {PAD}px 28px">'
            f'<!--inhalt-->{content}<!--/inhalt-->{_signature(firm, signer, lead, lang, extra)}</td></tr>')
    return (
        f'<!doctype html><html lang="{escape(lang)}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        '<meta name="supported-color-schemes" content="light dark">'
        f'<title>{escape(dc.title(subject))}</title>{_DARK}{_MSO}</head>'
        f'<body class="ix-bg" style="margin:0;padding:0;background:{GROUND}">'
        f'<span style="display:none;max-height:0;overflow:hidden;opacity:0">{pre}</span>'
        '<table role="presentation" class="ix-bg" width="100%" cellpadding="0" cellspacing="0" '
        f'style="background:{GROUND}"><tr><td align="center" style="padding:24px 12px 28px">'
        # Outlook am Computer kennt ``max-width`` nicht: dort hält eine feste Tabelle die 600 px.
        '<!--[if mso]><table role="presentation" width="600" align="center" cellpadding="0" '
        'cellspacing="0"><tr><td><![endif]-->'
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
        'style="max-width:600px"><tr><td>'
        '<table role="presentation" class="ix-card ix-line" width="100%" cellpadding="0" '
        f'cellspacing="0" style="background:#FFFFFF;border:1px solid {LINE};'
        f'border-radius:{CARD_R}px;border-collapse:separate;overflow:hidden">'
        f'{_head(subject, base, lang)}{body}'
        f'</table></td></tr>{_footer(firm, unsubscribe)}</table><!--[if mso]></td></tr></table><![endif]-->'
        '</td></tr></table></body></html>')
