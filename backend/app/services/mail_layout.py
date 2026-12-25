"""►►► **Ein Brief – jeder Absender** (die eine Mail-Vorlage des Hauses). ◄◄◄

Jede Mail, die das ERP hinausschickt – von Hand geschrieben oder automatisch –, ist
dieselbe Hülle: **Kopf** (Logo, Stichwort) · **Überschrift** · **Inhalt** · **Unterschrift**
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
* **Kopf = Briefkopf**: EIN weisses Bild über die ganze Breite – INEXXIO mit «Kranbau ·
  Fahrzeugbau · Service» links, «ehemals HS Steiner» rechts (Inhaber 07.12.2026); in jedem Modus
  gleich. Dann die Überschrift (= Betreff) in eigener Zeile.
* **Leicht** (Richtung E): eine weisse Karte mit 4 px Radius und Haarlinie auf hellem Grau,
  kein Kasten im Kasten; unter dem Briefkopf eine Haarlinie, so breit wie der Text.
* **Fusszeile unter der Karte**, mittig: Gesellschaft, Anschrift, E-Mail, Website – leise, grau.
* **Unten ein Bild, randlos** (``letter.promo`` in ``website/src/config/inquiry.mjs``): Stichwort
  und Titel stehen **im Bild** (``make-assets.mjs --mail``, je Sprache) – Gmail kehrt im dunklen
  Modus die Schriftfarben um, Bilder nicht; Outlook am Computer zeigt kein Hintergrundbild. Das
  ganze Bild ist der Link; der Satz steht im ``alt`` und in der Textfassung.
* **Der Absendername folgt daraus**: «Lea Muster | INEXXIO» bzw. «INEXXIO».
* **Links öffnen ein neues Fenster** (``target="_blank"``).
* **Eine Spalte, mittig, 600 px.** Wo der Client den dunklen Modus meldet (Apple Mail,
  Outlook), tragen dieselben Elemente die dunkle Palette (``_DARK``); Gmail kehrt selbst um und
  lässt Bilder stehen – darum sind Kopf und Werbefläche Bilder. Die Karte trägt eine Haarlinie,
  damit man sie überall sieht.

Das HTML ist **E-Mail-HTML** – Tabellen, Stile am Element, keine Webschrift, die man
braucht, Bilder als PNG. Daneben steht immer derselbe Inhalt als Text.
"""

import re
from dataclasses import dataclass, field
from html import escape
from typing import Any, Optional
from urllib.parse import quote, urlparse

from ..core.config import get_settings
from ..domain import communication as dc
from ..domain import tongue
from ..domain.tongue import say
from ..domain.words import joined

BRAND = "INEXXIO"
#: ►► **Der Briefkopf ist EIN Bild, weiss, randlos** (Inhaber 07.12.2026): links INEXXIO mit
#: «Kranbau · Fahrzeugbau · Service», rechts «ehemals HS Steiner» (``inexxio-horizontal-tagline-*``,
#: Design System), je Sprache der Mail ein eigenes – erzeugt von ``website/scripts/make-assets.mjs --mail``. Gmail kehrt im dunklen
#: Modus die Farben um, Bilder nicht: so bleiben die Logos in jedem Modus lesbar, ohne helle und
#: dunkle Fassung. ◄◄ Ältere Bilder (``logo``, ``kopf``, ``ehemals``, ``unterzeile``, ``nachfolge``)
#: bleiben im Ordner liegen: frühere Mails zeigen sie.
#: ►► **Neue Fassung = neuer Name** (Prüfsumme im Namen): Mailprogramme halten ein Bild an
#: derselben Adresse bis zu 8 Tage – ein korrigiertes Bild käme sonst nicht an (07.12.2026). ◄◄
HEAD = {"de": "/mail/briefkopf-f2c607d3.png", "fr": "/mail/briefkopf-fr-5059135c.png",
        "en": "/mail/briefkopf-en-6687aa6e.png", "it": "/mail/briefkopf-it-b1e67334.png"}
HEAD_W, HEAD_H = 600, 64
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
#: Der Grund um die Karte – Grau-100; die Linie unter dem Briefkopf Grau-300.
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
    """Wer unterschreibt: Name, E-Mail des Postfachs, Telefon – so steht es unter dem Gruss
    (auch im Entwurf der Eingabe, ``communication.channels``)."""
    return [signer.name if signer else firm.name, *(x for x in (firm.email, firm.phone) if x)]


def _signature_lines(firm: Firm, signer: Optional[Signer], body: str,
                     lang: str = "de", extra: Optional[Extra] = None) -> list[str]:
    """Gruss, dann wer unterschreibt."""
    hello = greeting_of(firm, body, extra, lang)
    return [*([hello, ""] if hello else []), *signature_lines(firm, signer)]


#: Der Trenner der Fusszeile – ein feiner senkrechter Strich wie auf dem Papier (``a4.SEP``), kein
#: Punkt (Inhaber 20.12.2026); als Zeichen, weil Mailprogramme Rahmen an Inline-Elementen verwerfen.
FOOT_SEP = f'&nbsp;<span style="color:{RULE}">|</span>&nbsp;'


def _footer_parts(firm: Firm) -> list[str]:
    """Die Fusszeile unter der Karte: Gesellschaft, Anschrift, E-Mail, Website."""
    return [x for x in (firm.name, ", ".join(firm.address), firm.email, _host()) if x]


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
#: ►► **Dieselbe Luft oben und unten** (Inhaber 10.12.2026): von der Linie unter dem Briefkopf zum
#: Betreff und von der Unterschrift zum Bild unten – so steht der Inhalt ruhig in der Karte. ◄◄
AIR = 16
#: ►► **Ecken wie überall** (`--r` im Token-Blatt, Inhaber 23.12.2026; fest, weil Mail keine Tokens kennt): Karte und Knopf 4 px. ◄◄
#: Die Bilder oben und unten tragen die Ecke selbst (``_EDGE``) – Gmail schneidet mit ``overflow`` nicht
#: überall ab, sonst stünde eine eckige Bildkante über der runden Haarlinie.
CARD_R, BTN_R = 4, 4
#: Die Ecke eines randlosen Bildes – innen an der Haarlinie (1 px), oben bzw. unten.
_EDGE = {"top": f"border-radius:{CARD_R - 1}px {CARD_R - 1}px 0 0",
         "bottom": f"border-radius:0 0 {CARD_R - 1}px {CARD_R - 1}px"}
#: Ein Link öffnet ein neues Fenster.
NEW = ' target="_blank" rel="noopener"'


#: ►► Drei Grössen, wie Googles eigene Mails (Inhaber 10.12.2026): Überschrift 20, alles andere
#: 14 – Text, Gruss, Knopf, Unterschrift; das ist die Grösse einer gewöhnlichen Mail in Gmail –,
#: Fusszeile 12. ◄◄
TEXT_SIZE = 14
SMALL = 12


def _p(content: str, size: int = TEXT_SIZE, color: str = INK, extra: str = "",
       cls: str = "ix-ink") -> str:
    return (f'<p class="{cls}" style="margin:0 0 {GAP}px;font-family:{FONT};font-size:{size}px;'
            f'line-height:{round(size * 1.6)}px;color:{color};{extra}">{content}</p>')


def _rich(par: str) -> str:
    """Ein Absatz: maskiert, Zeilenumbrüche bleiben, Adressen werden Links."""
    out = escape(par).replace("\n", "<br>")
    return re.sub(r"(https?://[^\s<]+)",
                  lambda m: f'<a class="ix-ink" href="{m.group(1)}"{NEW} style="color:{INK}">'
                            f'{m.group(1)}</a>', out)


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
    button = (f'<table role="presentation" cellpadding="0" cellspacing="0"><tr>'
              f'<td class="ix-btn" style="border-radius:{BTN_R}px;background:{INK}">'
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
    return _label(a.title) + f'<div style="margin:0 0 {GAP}px">{text}{button}{note}</div>'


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


def _signature(firm: Firm, signer: Optional[Signer], body: str, lang: str = "de",
               extra: Optional[Extra] = None) -> str:
    """►►► **Wie ein Brief** – der Gruss gehört zum Text (gleiche Schrift, gleiche Farbe), dann
    gleich darunter, ohne Strich (Inhaber 07.12.2026), das Bild und daneben Name,
    E-Mail des Postfachs, Telefon. ◄◄◄"""
    link = f'class="ix-t2" style="color:{TEXT_2};text-decoration:none"'
    lines = [f'<div class="ix-ink" style="font-weight:600;'
             f'color:{INK}">{escape(signer.name if signer else firm.name)}</div>']
    if firm.email:
        lines.append(f'<div><a {link} href="mailto:{escape(firm.email)}">{escape(firm.email)}</a></div>')
    if firm.phone:
        lines.append(f'<div><a {link} href="tel:{escape(firm.tel or firm.phone)}">'
                     f'{escape(firm.phone)}</a></div>')
    pic = (f'<td width="{SIGNET_SIZE}" valign="middle" style="width:{SIGNET_SIZE}px;'
           f'padding:0 14px 0 0">{_avatar(signer)}</td>')
    who = (f'<table role="presentation" cellpadding="0" cellspacing="0"><tr>{pic}'
           f'<td class="ix-t2" valign="middle" style="font-family:{FONT};font-size:{TEXT_SIZE}px;'
           f'line-height:20px;color:{TEXT_2}">{"".join(lines)}</td></tr></table>')
    hello = greeting_of(firm, body, extra, lang)
    greeting = _p(escape(hello), extra="margin-bottom:12px") if hello else ""
    return greeting + who


#: Das Bild unten – randlos, 600 × 150 (dreifach gerechnet); am Handy schmaler, gleiches Format.
PROMO_W, PROMO_H = 600, 150


def _promo(lang: str = "de") -> str:
    """►►► **Das Bild unten – randlos, die eine kleine Werbefläche der Mail.** ◄◄◄ Stichwort und
    Titel stehen im Bild (``letter.promo.src`` mit ``{lang}``), der Satz im ``alt``; das ganze Bild
    ist der Link. Beim Newsletter steht der Abmeldelink in der Fusszeile."""
    p = letter(lang)["promo"]
    base = get_settings().frontend_base_url.rstrip("/")
    src = base + p["src"].replace("{lang}", lang)
    alt = f'{p["title"]} – {p["text"]}'
    return (f'<tr><td style="padding:0;font-size:0;line-height:0;{_EDGE["bottom"]}">'
            f'<a href="{escape(base + p["href"])}"'
            f'{NEW} style="display:block"><img src="{escape(src)}" width="{PROMO_W}" '
            f'height="{PROMO_H}" alt="{escape(alt)}" style="display:block;width:100%;'
            f'max-width:{PROMO_W}px;height:auto;border:0;{_EDGE["bottom"]}"></a></td></tr>')


#: Der dunkle Modus – dort, wo der Client ihn meldet (Apple Mail, Outlook, iOS). Gmail
#: liest ihn nicht und kehrt die Farben selbst um; darum hängt nichts an einer Fläche.
_DARK_BG, _DARK_CARD, _DARK_LINE = "#111111", "#1F1F1F", "#3A3936"
_DARK = ('<style>:root{color-scheme:light dark;supported-color-schemes:light dark}'
         '@media (max-width:620px){.ix-pad{padding-left:24px!important;'
         'padding-right:24px!important}'
         '}'
         '@media (prefers-color-scheme:dark){'
         f'body,.ix-bg{{background:{_DARK_BG}!important}}.ix-card{{background:{_DARK_CARD}!important}}'
         '.ix-ink{color:#EDEBE7!important}.ix-t2{color:#C4C0BA!important}'
         '.ix-t3{color:#9C978F!important}'
         f'.ix-line{{border-color:{_DARK_LINE}!important}}.ix-fill{{background:{_DARK_LINE}!important}}'
         '.ix-ok{background:#46B176!important}.ix-ring{border-color:#EDEBE7!important}'
         '.ix-btn{background:#EDEBE7!important;color:#111111!important}}</style>')


def _rule() -> str:
    """►► **Die Linie unter dem Briefkopf** (Inhaber 07.12.2026): eine Haarlinie, so breit wie der
    Text – nicht bis zum Rand; im hellen Modus trennt sie Kopf und Inhalt auf derselben weissen
    Fläche. ◄◄"""
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
            f'<td class="ix-line" style="border-top:1px solid {RULE};font-size:0;line-height:0;'
            f'height:{AIR}px">&nbsp;</td></tr></table>')


def head_alt(lang: str) -> str:
    """Was der Briefkopf sagt – wo ein Programm keine Bilder zeigt."""
    with tongue.speaking(lang):
        return say("INEXXIO – Kranbau | Fahrzeugbau | Service – ehemals HS Steiner")


def _letterhead(base: str, lang: str) -> str:
    """►► **Der Briefkopf** – ein weisses Bild über die ganze Breite der Karte, wie das Bild unten;
    in jedem Modus gleich; ein Klick führt auf die Website (Inhaber 10.12.2026). ◄◄"""
    return (f'<tr><td style="padding:0;font-size:0;line-height:0;{_EDGE["top"]}"><a href="{escape(base)}"{NEW} '
            f'style="display:block"><img src="{base}{HEAD[tongue.of(lang)]}" '
            f'width="{HEAD_W}" height="{HEAD_H}" alt="{escape(head_alt(lang))}" style="display:block;width:100%;'
            f'max-width:{HEAD_W}px;height:auto;border:0;{_EDGE["top"]}"></a></td></tr>')


def _footer(firm: Firm, unsubscribe: Optional[Unsubscribe] = None) -> str:
    """Die leise Zeile unter der Karte, mittig – Gesellschaft, Anschrift, E-Mail, Website; beim
    Newsletter darunter der Abmeldelink. Selbst verlinkt und grau, damit kein Mailprogramm die
    Anschrift zum blauen Link macht."""
    link = f'class="ix-t3" style="color:{TEXT_3};text-decoration:none"'
    base = get_settings().frontend_base_url.rstrip("/")
    where = ", ".join(firm.address)
    maps = "https://www.google.com/maps/search/?api=1&query=" + quote(f"{firm.name}, {where}")
    parts = [escape(firm.name),
             *([f'<a {link} href="{escape(maps)}"{NEW}>{escape(where)}</a>'] if where else []),
             *([f'<a {link} href="mailto:{escape(firm.email)}">{escape(firm.email)}</a>']
               if firm.email else []),
             f'<a {link} href="{escape(base)}"{NEW}>{escape(_host())}</a>']
    off = (f'<br>{escape(unsubscribe.text)} <a class="ix-t3" href="{escape(unsubscribe.url)}"{NEW} '
           f'style="color:{TEXT_3};text-decoration:underline">{escape(unsubscribe.label)}</a>'
           if unsubscribe else "")
    return (f'<tr><td class="ix-pad ix-t3" align="center" style="padding:18px {PAD}px 0;'
            f'font-family:{FONT};font-size:12px;line-height:18px;color:{TEXT_3};text-align:center">'
            f'{FOOT_SEP.join(parts)}{off}</td></tr>')


_LANG = re.compile(r'<html lang="(\w+)"')


def language_of(html: Optional[str]) -> str:
    """Die Sprache einer gebauten Mail – sie steht in ihr selbst (``<html lang>``)."""
    found = _LANG.search(html or "")
    return tongue.of(found.group(1) if found else None)


def _html(subject: str, lead: str, firm: Firm, signer: Optional[Signer],
          extra: Optional[Extra], unsubscribe: Optional[Unsubscribe] = None,
          lang: str = "de") -> str:
    """Eine weisse Karte, 600 px, mittig auf hellem Grau: der Briefkopf, die Überschrift, Inhalt
    und Gruss, der kurze Strich, die Unterschrift, das Bild randlos; darunter die Fusszeile."""
    base = get_settings().frontend_base_url.rstrip("/")
    pars = _paragraphs(lead)
    pre = escape((pars[0] if pars else "")[:140])
    content = "".join(_p(_rich(p)) for p in pars) + _extra(extra, firm)
    title = (f'<h1 class="ix-ink ix-h1" style="margin:0 0 16px;font-family:{DISPLAY};'
             f'font-size:20px;line-height:26px;font-weight:700;letter-spacing:-0.025em;'
             f'color:{INK}">{escape(dc.title(subject))}</h1>')
    body = (f'<tr><td class="ix-pad" style="padding:0 {PAD}px {AIR}px">{_rule()}{title}'
            f'<!--inhalt-->{content}<!--/inhalt-->{_signature(firm, signer, lead, lang, extra)}</td></tr>')
    return (
        f'<!doctype html><html lang="{escape(lang)}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        '<meta name="supported-color-schemes" content="light dark">'
        f'<title>{escape(dc.title(subject))}</title>{_DARK}</head>'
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
        f'{_letterhead(base, lang)}{body}{_promo(lang)}'
        f'</table></td></tr>{_footer(firm, unsubscribe)}</table><!--[if mso]></td></tr></table><![endif]-->'
        '</td></tr></table></body></html>')
