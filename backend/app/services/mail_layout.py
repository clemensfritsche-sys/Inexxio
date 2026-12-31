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
  **Bild gehört zum Namen** (U123): das Foto der Person, die unterschreibt
  (``services/portrait``), sonst das Zeichen des Hauses (``SIGNET``). Telefon
  und E-Mail sind die der Gesellschaft – keine Funktion, keine Direktnummer, nie «Ihr Team».
* **Wie ein Brief** (Inhaber 28.11.2026, Artefakt «Mail-Layout INEXXIO»): der Gruss («Beste
  Grüsse aus <Ort>») gehört zum Text – gleiche Schrift, gleiche Farbe –, gleich darunter die
  **Unterschrift** (ohne Strich, Inhaber 07.12.2026): das Bild in der Schräge,
  daneben Name, die E-Mail des Postfachs und die Telefonnummer, je eine Zeile.
* **Oben steht nur die Überschrift** (= Betreff, Inhaber 28.12.2026), kein Logo, keine Linie.
* **Leicht** (Richtung E): eine weisse Karte mit 4 px Radius und Haarlinie auf hellem Grau,
  kein Kasten im Kasten.
* **Fusszeile unter der Karte**, grau: links INEXXIO, rechts «ehemals HS Steiner», dazwischen die Tätigkeiten,
  Gesellschaft, Anschrift, Website.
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
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, urlparse

from ..core.config import get_settings
from ..domain import communication as dc
from ..domain import tongue
from ..domain.tongue import say
from ..domain.words import joined

BRAND = "INEXXIO"
#: ►► **Die Logos stehen klein und grau in der Fusszeile** (Inhaber 28.12.2026): links INEXXIO, rechts «ehemals» über
#: HS Steiner in der Sprache der Mail, dazwischen Text – erzeugt von ``website/scripts/make-assets.mjs --mail``.
#: **Ein mittleres Grau auf durchsichtigem Grund**: Gmail kehrt im dunklen Modus die Farben um, Bilder nicht – das Grau
#: liest sich auf hellem und auf dunklem Grund und braucht kein weisses Schild. ◄◄
#: Ältere Bilder (``briefkopf``, ``logo``, ``logos``, ``kopf``, ``ehemals``, ``unterzeile``, ``nachfolge``)
#: bleiben im Ordner liegen: frühere Mails zeigen sie.
#: ►► **Neue Fassung = neuer Name** (Prüfsumme im Namen): Mailprogramme halten ein Bild an
#: derselben Adresse bis zu 8 Tage – ein korrigiertes Bild käme sonst nicht an (07.12.2026). ◄◄
MARK = "/mail/fuss-inexxio-a4183483.png"
FORMER = {"de": "/mail/fuss-ehemals-de-4e67c239.png", "fr": "/mail/fuss-ehemals-fr-0fb39df8.png",
          "en": "/mail/fuss-ehemals-en-039677b1.png", "it": "/mail/fuss-ehemals-it-d7cbd13e.png"}
MARK_W, MARK_H, FORMER_W, FORMER_H = 67, 18, 88, 28
#: ►► **Das Bild der Unterschrift – EIN Bild für jede Mail** (Inhaber 10.12.2026): das Zeichen von
#: INEXXIO weiss auf Rot in der Schräge, durchsichtiger Grund – kein Profilbild, nichts zu rechnen,
#: in jedem Modus gleich (``make-assets.mjs --mail``). **So hoch wie der Text daneben** (drei Zeilen
#: à 20 px: vom oberen Rand der ersten bis zur Grundlinie der letzten ≈ 50 px), mittig gestellt.
#: ◄◄ Ältere Mails fragen ``/api/v1/mail/portrait/…`` – sie bekommen dieses Bild
#: (``routers/communication``); ältere Fassungen bleiben im Ordner liegen.
SIGNET = "/mail/signet-9cd4a0f9.gif"
SIGNET_SIZE = 50
FONT = "Inter, Arial, Helvetica, sans-serif"


@dataclass(frozen=True)
class Picture:
    """Ein Bild im Text einer Mail: die Datei in ``app/assets/mail``, doppelt gerechnet, und seine Grösse in der Mail."""
    file: str
    width: int
    height: int


#: ►►► **Ein Bild mitten im Text** (Inhaber 31.12.2026): steht einer dieser Sätze allein auf einem Absatz, zeigt die Mail
#: dort das Bild. ◄◄◄ Im Verlauf und im Textteil bleibt der Satz stehen: er sagt, was zu sehen ist. Hinaus geht das Bild
#: **in** der Mail (``mailbox._mime``), nicht als Adresse: Outlook hält Bilder von aussen zurück.
#: Neue Fassung = neuer Name (Prüfsumme).
PICTURES = {"[Bild: Heiri Steiner und Clemens Fritsche]": Picture("heiri-clemens-d21fbdca.jpg", 518, 330)}


@dataclass(frozen=True)
class Tile:
    """Bild, ein Satz und ein Knopf auf die Startseite – was wir für diesen Kunden machen."""
    picture: Picture
    alt: str
    title: str
    label: str


#: ►► **Bild mit Knopf im Text** (Inhaber 31.12.2026): steht so ein Satz allein auf einem Absatz, zeigt die Mail dort das
#: Bild, daneben Satz und Knopf. Der Knopf führt immer auf die Startseite. ◄◄
TILES = {
    "[Kachel: Heukran]": Tile(Picture("kachel-heukran-0bd8d2bd.jpg", 260, 184), "Heukran mit Greifer",
                              "Vom Greifer bis zur ganzen Anlage", "Rund um Ihren Kran"),
    "[Kachel: Fahrmischer]": Tile(Picture("kachel-mischer-3d12fc99.jpg", 260, 184), "Fahrmischer in der Halle",
                                  "Von der Rinne bis zur neuen Trommel", "Rund um den Fahrmischer"),
    "[Kachel: Hallenkran]": Tile(Picture("kachel-hallenkran-b8e05a77.jpg", 260, 184), "Kettenzug an der Kranschiene",
                                 "Vom Kettenzug bis zum Kran nach Mass", "Rund um Ihre Krane"),
}
#: Jedes Bild, das im Text stehen kann.
_CARRIED = [*PICTURES.values(), *(t.picture for t in TILES.values())]
_PICTURE_DIR = Path(__file__).resolve().parent.parent / "assets" / "mail"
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
    entscheidet der Absender; wie er unterschreibt, steht nur hier. ``photo``: die Kopie ihres Fotos
    (``outbox.signer``)."""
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
    pars = [p.split("\n") for p in _paragraphs(lead) if p not in PICTURES and p not in TILES]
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


def _tiles_as_text(body: str) -> str:
    """Die Textfassung sagt Satz und Adresse, wo das HTML Bild und Knopf zeigt."""
    if not any(mark in body for mark in TILES):
        return body
    return "\n\n".join(f"{t.title}\n{t.label}: {_home()}" if (t := TILES.get(p)) else p for p in _paragraphs(body))


def text(subject: str, body: str, firm: Firm, signer: Optional[Signer],
         unsubscribe: Optional[Unsubscribe] = None, lang: str = "de",
         extra: Optional[Extra] = None) -> str:
    off = [f"{unsubscribe.text} {unsubscribe.label}: {unsubscribe.url}"] if unsubscribe else []
    return "\n".join([dc.title(subject), "", _tiles_as_text(body), "", *_signature_lines(firm, signer, body, lang, extra),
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


#: ►► Drei Grössen, wie Googles eigene Mails (Inhaber 10.12.2026): Überschrift 18
#: (Inhaber 28.12.2026), alles andere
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


def _picture_url(p: Picture) -> str:
    return f"{get_settings().frontend_base_url.rstrip('/')}/api/v1/mail/picture/{p.file}"


def picture_file(name: str) -> Optional[bytes]:
    """Die Datei eines Bildes aus ``PICTURES`` oder ``TILES`` – nur dieser, sonst ``None``."""
    known = any(p.file == name for p in _CARRIED)
    return (_PICTURE_DIR / name).read_bytes() if known else None


def carried(html: str) -> tuple[str, dict[str, bytes]]:
    """►► **Die Bilder im Text reisen in der Mail mit**: jede Adresse aus ``PICTURES`` und ``TILES`` wird zu ``cid:<Datei>`` – zurück
    kommen das HTML und die Dateien dazu. ◄◄"""
    found: dict[str, bytes] = {}
    for p in _CARRIED:
        if (url := escape(_picture_url(p))) in html:
            html = html.replace(url, f"cid:{p.file}")
            found[p.file] = (_PICTURE_DIR / p.file).read_bytes()
    return html, found


def _home() -> str:
    return get_settings().frontend_base_url.rstrip("/") + "/"


def _tile(t: Tile) -> str:
    """Links das Bild, rechts Satz und Knopf; am Handy untereinander, das Bild so breit wie der Text."""
    w, url = t.picture.width, escape(_home())
    picture = (f'<a href="{url}"{NEW}><img class="ix-pic" src="{escape(_picture_url(t.picture))}" width="{w}" '
               f'alt="{escape(t.alt)}" style="display:block;width:{w}px;max-width:100%;height:auto;border:0;'
               f'border-radius:{CARD_R}px"></a>')
    words = (f'<div class="ix-beside" style="padding-top:44px"><div class="ix-ink" style="font-family:{FONT};font-size:16px;'
             f'line-height:23px;font-weight:600;color:{INK}">{escape(t.title)}</div>'
             f'<div style="padding-top:6px">{_button(t.label, _home(), side=14)}</div></div>')
    return f'<div style="margin:8px 0 {GAP + 8}px">{_pair(picture, w + 20, words, INNER - w - 20, wide=True)}</div>'


def _paragraph(par: str) -> str:
    """Ein Absatz des Texts – oder das Bild, das er nennt (``PICTURES``, ``TILES``)."""
    if par in TILES:
        return _tile(TILES[par])
    p = PICTURES.get(par)
    if p is None:
        return _p(_rich(par))
    alt = escape(par.strip("[]").removeprefix("Bild: "))
    return (f'<p style="margin:4px 0 {GAP + 4}px"><img src="{escape(_picture_url(p))}" width="{p.width}" alt="{alt}" '
            f'style="display:block;width:100%;max-width:{p.width}px;height:auto;border:0;border-radius:{CARD_R}px"></p>')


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


def _button(label: str, url: str, side: int = 20) -> str:
    """Der eine Knopf der Mail. Outlook am Computer kennt den Innenabstand eines Links nicht: dort trägt ihn die Zelle
    (``mso-padding-alt``)."""
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin-top:6px"><tr>'
            f'<td class="ix-btn" style="mso-padding-alt:10px {side}px;border-radius:{BTN_R}px;background:{INK}">'
            f'<a class="ix-btn" href="{escape(url)}"{NEW} style="display:inline-block;'
            f'padding:10px {side}px;font-family:{FONT};font-size:{TEXT_SIZE}px;font-weight:600;'
            f'line-height:20px;color:#FFFFFF;text-decoration:none;border-radius:{BTN_R}px">'
            f'{escape(label)}</a></td></tr></table>')


def _action(a: Optional[Action]) -> str:
    """Ein Knopf in der Farbe der Schrift – der eine laute Punkt der Mail, ohne Kasten."""
    if a is None:
        return ""
    text = _p(escape(a.text), size=14, extra="margin:0 0 16px") if a.text else ""
    button = _button(a.label, a.url)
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


def _pair(left: str, left_w: int, right: str, right_w: int, wide: bool = False) -> str:
    """►► **Zwei nebeneinander, am Handy untereinander** – ohne Media Query, die nicht jedes Programm liest: zwei
    Blöcke mit fester Höchstbreite, der zweite rutscht darunter, sobald beide nicht mehr passen. Outlook am Computer
    bekommt eine feste Tabelle. ``wide``: untereinander nimmt jeder Block die ganze Breite. ◄◄"""
    cls = ' class="ix-full"' if wide else ""
    blocks = "<!--[if mso]></td><![endif]-->".join(
        f'<!--[if mso]><td width="{w}" valign="top"><![endif]-->'
        f'<div{cls} style="display:inline-block;width:100%;max-width:{w}px;vertical-align:top;text-align:left">'
        f'{part}</div>' for part, w in ((left, left_w), (right, right_w)))
    return ('<div style="font-size:0;text-align:left">'
            f'<!--[if mso]><table role="presentation" width="{left_w + right_w}" cellpadding="0" cellspacing="0"><tr>'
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
         'padding-right:24px!important}.ix-side{padding-top:16px!important}'
         '.ix-full{max-width:100%!important}.ix-pic{width:100%!important}.ix-beside{padding-top:14px!important}}'
         # Sehr schmal (320 px): der Rand gibt nach, sonst wäre das Bild der Übergabe 4 px zu breit.
         '@media (max-width:350px){.ix-pad{padding-left:20px!important;padding-right:20px!important}}'
         # Die Fusszeile am Handy: die Logos nebeneinander, der Text darunter; sie bricht vor der Website um.
         '@media (max-width:480px){.ix-wide{display:none!important}.ix-host{display:block!important}'
         '.ix-foot{width:auto!important}.ix-former{padding-left:28px!important}.ix-low{display:block!important}}'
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


def _head(subject: str) -> str:
    """►► **Oben steht nur der Betreff** (Inhaber 28.12.2026): die Logos daneben drängten sich vor. ◄◄"""
    return (f'<tr><td class="ix-pad" style="padding:32px {PAD}px 0">'
            f'<h1 class="ix-ink" style="margin:0;padding:0 0 {GAP}px;font-family:{DISPLAY};'
            f'font-size:{TITLE_SIZE}px;line-height:26px;font-weight:700;letter-spacing:-0.025em;'
            f'color:{INK}">{escape(dc.title(subject))}</h1></td></tr>')


def _logo(src: str, w: int, h: int, alt: str) -> str:
    """Ein graues Logo der Fusszeile – ein Klick führt auf die Website (Inhaber 10.12.2026)."""
    base = escape(get_settings().frontend_base_url.rstrip("/"))
    return (f'<a class="ix-t3" href="{base}"{NEW} style="display:block;width:{w}px;font-family:{FONT};font-size:{SMALL}px;'
            f'line-height:14px;color:{TEXT_3};text-align:left;text-decoration:none"><img src="{base}{src}" width="{w}" '
            f'height="{h}" alt="{escape(alt)}" style="display:block;width:{w}px;height:{h}px;border:0"></a>')


def _footer(firm: Firm, unsubscribe: Optional[Unsubscribe] = None, lang: str = "de") -> str:
    """►► **Eine ruhige Zeile unter der Karte** (Inhaber 28.12.2026): an ihrem Rand links INEXXIO, rechts «ehemals HS
    Steiner», dazwischen die Tätigkeiten und darunter Gesellschaft, Anschrift, Website; beim Newsletter der
    Abmeldelink. ◄◄ Am Handy steht der Text unter den Logos: dieselben Wörter, ein zweites Mal da und nur dort sichtbar
    (Outlook am Computer lässt sie weg). Selbst verlinkt und grau, damit kein Mailprogramm die Anschrift blau macht."""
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
    with tongue.speaking(lang):
        does, former = say("Kranbau | Fahrzeugbau | Service"), say("ehemals HS Steiner")
    words = f'{escape(does).replace(" | ", FOOT_SEP)}<br>{FOOT_SEP.join(parts)}{host}{off}'
    style = f'font-family:{FONT};font-size:{SMALL}px;line-height:18px;color:{TEXT_3};text-align:center'
    cell = f'width="{FORMER_W}" valign="middle" style="width:{FORMER_W}px'
    return ('<tr><td align="center" style="padding:12px 0 0">'
            '<table role="presentation" class="ix-foot" width="100%" cellpadding="0" cellspacing="0"><tr>'
            f'<td class="ix-mark" {cell}">{_logo(MARK, MARK_W, MARK_H, BRAND)}</td>'
            f'<td class="ix-wide ix-t3" align="center" valign="middle" style="{style}">{words}</td>'
            f'<td class="ix-former" {cell}">{_logo(FORMER[tongue.of(lang)], FORMER_W, FORMER_H, former)}</td></tr></table>'
            f'<div class="ix-low ix-t3" style="display:none;mso-hide:all;padding:8px 0 0;{style}">{words}</div></td></tr>')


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
    """Eine weisse Karte, 600 px, mittig auf hellem Grau: der Betreff, Inhalt und Gruss,
    die Unterschrift mit dem Bild daneben; darunter die Fusszeile mit den Logos."""
    pars = _paragraphs(lead)
    pre = escape(preheader(lead))
    content = "".join(_paragraph(p) for p in pars) + _extra(extra, firm)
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
        f'{_head(subject)}{body}'
        f'</table></td></tr>{_footer(firm, unsubscribe, lang)}</table><!--[if mso]></td></tr></table><![endif]-->'
        '</td></tr></table></body></html>')
