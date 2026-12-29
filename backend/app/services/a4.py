"""►►► **Die EINE Dokumentvorlage** – Offerte, Rechnung, Quittung, Lohnabrechnung, die
Rechtstexte, verfasste Papiere: immer derselbe Aufbau. ◄◄◄

A4, Ränder 20 mm, rechte Spalte ab 118 mm. Seite 1: der Dokumenttyp gross und blass oben
links, das Logo mit Unterzeile (39 mm) oben rechts, darunter auf der Haarlinie EINE Zeile Nummer | Datum;
darunter links die Anschrift (Fensterkuvert), rechts die Fakten – **zuoberst fett der rote Faden**
(``Doc.refs``: «Auftrag 100000206», «Offerte 100000210»), eine feine Linie, dann die übrigen Fakten
(Inhaber 20.12.2026, B1). Die Art eines Papiers kann als fette erste Zeile über den Positionen stehen
(``Doc.lead``, B2: «Anzahlung 30 % auf das Total …»). Positionen, Summe, Konditionen. **Der Absender
steht an EINER Stelle**: in der Fusszeile (Name, Sitz, MWST-Nummer, Seitenzahl). Bei einer
Rechnung darunter der Schweizer Zahlteil. **Die AGB hängen an keinem Papier** (Inhaber 20.12.2026):
die Offerte nennt sie in einem Satz mit Fassung und Link (``Doc.agb``), sonst steht nichts davon da.
**Getrennt wird mit einem senkrechten Strich** (``joined``), nie mit einem Punkt.

Wie ``mail_layout.compose`` für Mails: die Daten kommen aus dem Beleg (``voucher_docs``),
hier steht nur, wie sie auf Papier aussehen. **Das Ergebnis ist eigenständiges HTML** – es
wird als Dokument eingefroren (Feld ``voucher.doc``), im Browser gezeigt und von ihm als PDF
gedruckt (A4-Druckstil, keine PDF-Bibliothek).
"""

import base64
import json
import re
from dataclasses import dataclass, field
from html import escape, unescape
from pathlib import Path
from typing import Optional

from ..domain import tongue
from ..domain.tongue import say
from . import legal

_ASSETS = Path(__file__).resolve().parent.parent / "assets"
#: Die Wortmarke mit «Kranbau · Fahrzeugbau · Service» (Design System, Inhaber 07.12.2026), als
#: Vektor im Papier – scharf in jeder Grösse und im Druck. Je Sprache eine Datei: das Logo folgt der Sprache des Texts.
_LOGO = {lang: base64.b64encode((_ASSETS / f"logo-unterzeile{'' if lang == tongue.SOURCE else '-' + lang}.svg").read_bytes()).decode()
         for lang in tongue.LANGUAGES}


def _font(family: str, weight: str, file: str) -> str:
    data = base64.b64encode((_ASSETS / "fonts" / file).read_bytes()).decode()
    return (f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:normal;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}")


#: **Die Schrift steckt im Papier** – kein Abruf bei Google (Datenschutz), und die Zeilen
#: fallen überall gleich, also auch die Seiten (``_paginate``).
_FONTS = ("<style>" + _font("Inter", "100 900", "inter-latin-wght-normal.woff2")
          + _font("Inter Tight", "600 700", "inter-tight-latin-wght-600-700.woff2")
          + "</style>")

#: Die Werte der Design-Tokens – das Papier steht für sich (eingefroren, gedruckt) und kann
#: die Stylesheets der Seite nicht erben.
_STYLE = """
:root{--fg-1:#0A0A0B;--fg-2:#44464A;--fg-3:#5E6064;--fg-4:#A3A5AA;--line:#E3E4E7;
--soft:#E3E4E7;--ok:#1E7F46;--bad:#C8140F;
--display:'Inter Tight','Inter','Helvetica Neue',Arial,sans-serif;
--body:'Inter','Helvetica Neue',Arial,sans-serif;color-scheme:light}
@page{size:A4;margin:0}
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:transparent}
body{font-family:var(--body);color:var(--fg-1);font-size:13px;line-height:1.45;
-webkit-print-color-adjust:exact;print-color-adjust:exact}
.sheets{display:flex;flex-direction:column;align-items:center;gap:32px}
.sheet{position:relative;width:210mm;min-height:297mm;background:#fff;
padding:16mm 20mm 12mm;display:flex;flex-direction:column;overflow:hidden;
box-shadow:0 1px 2px rgba(10,10,11,.06),0 12px 40px rgba(10,10,11,.10);border-radius:4px}
.top{display:flex;justify-content:space-between;align-items:center;gap:16px}
.word{font:600 var(--size,64px)/1.05 var(--display);letter-spacing:-.045em;color:var(--soft);
white-space:nowrap;padding-bottom:4px}
.logo{width:39mm;height:auto;flex:0 0 auto}
.meta{margin:4px 0 0;padding-bottom:10px;border-bottom:1px solid var(--line);font-size:11px;color:var(--fg-3)}
.head{margin-top:12mm;display:grid;grid-template-columns:98mm 1fr}
.to{padding-right:8mm;font-size:13.5px;line-height:1.55}
.facts{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;align-content:start;align-items:baseline}
.lbl{font-size:10.5px;color:var(--fg-3)}
.num{font-variant-numeric:tabular-nums;white-space:nowrap}
.fact{font-size:12.5px}
.ref{font-size:12.5px;font-weight:600;color:var(--fg-1)}
.refline{grid-column:1/-1;border-top:1px solid var(--line);margin:1px 0}
.lead{margin:14mm 0 0;font-size:13px;font-weight:600;line-height:1.45}
.lead+table.pos{margin-top:6mm}
.lead+.after{margin-top:3mm!important}
.lead+.sum{margin-top:6mm}
table.pos{width:100%;border-collapse:collapse;margin-top:14mm}
table.pos th{padding:0 0 10px;font-weight:600;text-align:left;white-space:nowrap}
table.pos th.r,table.pos td.r{text-align:right}
table.pos td{padding:11px 0;border-top:1px solid var(--line);vertical-align:top}
table.pos th:not(:last-child),table.pos td:not(:last-child){padding-right:12px}
table.fit{table-layout:fixed;margin-top:0}
table.fit th{line-height:1.25;padding-bottom:5px;vertical-align:bottom}
table.fit td.t{overflow-wrap:anywhere}
table.fit .sub{font-size:.9em;margin-top:0}
.sub{font-size:11.5px;color:var(--fg-3);margin-top:2px}
.part{color:var(--fg-1)}
.sum{margin:4px 0 0 auto;width:fit-content;min-width:300px;max-width:100%;display:grid;
grid-template-columns:1fr auto;gap:6px 24px;padding-top:12px;border-top:1px solid var(--line)}
.sum .k{color:var(--fg-3)}.sum .v{text-align:right}
.sum .tot{grid-column:1/-1;display:flex;justify-content:space-between;gap:24px;margin-top:4px;
font:700 15px var(--body);padding-top:10px;border-top:1.5px solid var(--fg-1)}
.note{grid-column:1/-1;font-size:11px;color:var(--fg-3);white-space:normal;width:0;min-width:100%}
.terms{margin-top:12mm;display:grid;gap:16px}
.terms .v{margin-top:4px;font-size:12.5px}
.agbline{margin:14px 0 0;font-size:11.5px;color:var(--fg-3)}
.agbline a{color:var(--fg-2)}
.after{margin-top:22px;font-size:13px}
.pays{margin-top:22px;display:grid;grid-template-columns:110px 1fr auto;gap:6px 14px;
font-size:12.5px}
.foot{margin-top:auto;padding-top:10mm}
.foot div{display:flex;justify-content:space-between;gap:16px;padding-top:10px;
border-top:1px solid var(--line);font-size:9.5px;color:var(--fg-3)}
.slip{position:relative;flex:0 0 auto;height:105mm;margin:6mm -20mm -12mm;
font-family:Arial,Helvetica,'Liberation Sans',sans-serif;color:#000;
font-style:normal;font-weight:400;break-inside:avoid;page-break-inside:avoid}
.slip>*{position:absolute}
.slip .vl{left:62mm;top:0;bottom:0;border-left:.2mm solid #000}
.slip .hl{left:0;right:0;top:0;border-top:.2mm solid #000}
.slip .cut{left:0;right:0;top:-4mm;text-align:center;font-size:7pt;line-height:3.5mm}
.slip .sc{width:4mm;height:4mm;background:#fff;display:block}
.slip .sch{left:7mm;top:-2.1mm}.slip .scv{left:60.1mm;top:7mm;transform:rotate(90deg)}
.slip .rc{left:5mm;top:5mm;width:52mm;height:95mm}
.slip .pp{left:67mm;top:5mm;width:51mm;height:95mm}
.slip .pi{left:118mm;top:5mm;width:87mm;height:85mm;overflow:hidden}
.slip .t{font-size:11pt;font-weight:700;line-height:11pt;height:7mm}
.slip .rc .inf{height:56mm;overflow:hidden}
.slip .rc .k{font-size:6pt;font-weight:700;line-height:9pt}
.slip .rc .v{font-size:8pt;line-height:9pt}
.slip .rc .gap{margin-top:9pt}
.slip .pp .k,.slip .pi .k{font-size:8pt;font-weight:700;line-height:11pt}
.slip .pp .v,.slip .pi .v{font-size:10pt;line-height:11pt}
.slip .pi .gap{margin-top:11pt}
.slip .amt{position:absolute;left:0;top:63mm;display:flex}
.slip .rc .amt div:first-child{width:12mm}.slip .pp .amt div:first-child{width:15mm}
.slip .acc{position:absolute;right:0;top:77mm;font-size:6pt;font-weight:700;line-height:9pt}
.slip .qr{position:absolute;left:0;top:12mm;width:46mm;height:46mm;overflow:hidden}
.slip .qr svg{width:46mm;height:46mm;display:block}
.slip .qr>div{height:100%;border:.2mm solid #000;font-size:8pt;line-height:11pt}
.slip .blank{display:block;margin-top:1pt}
.legal h3{font:600 13px/1.45 var(--body);margin:16px 0 0}
.legal p,.legal li{margin:4px 0 0;font-size:12px;line-height:1.55;color:var(--fg-2);
text-align:justify;hyphens:auto;-webkit-hyphens:auto}
.legal .money{display:flex;padding:3px 0;border-bottom:1px solid var(--line);font-size:12px;line-height:1.55;color:var(--fg-2)}
.legal .money span{flex:1}.legal .money b{width:95px;text-align:right;font-weight:inherit;font-variant-numeric:tabular-nums}
.legal .money.sum{font-weight:600;color:var(--fg-1)}
.legal .ptitle{font:600 17px/1.3 var(--display);letter-spacing:-.01em;color:var(--fg-1);margin:6mm 0 0}
.legal ul{margin:4px 0 0;padding-left:18px}
.legal .intro p{font-size:12.5px;color:var(--fg-2)}
.legal .sig{display:inline-block;width:46%;margin:14mm 3% 0 0;vertical-align:top}
.legal .sigline{height:22mm;border-bottom:1px solid var(--fg-3);display:flex;align-items:flex-end;
gap:8px;font-size:10.5px;color:var(--fg-3)}
.legal .sigline img{max-height:20mm;max-width:60%}
.sigs{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10mm 12mm;margin-top:12mm}
.sigs .who{font-size:11px;line-height:1.45;color:var(--fg-3);min-height:16px}
.sigs .row{display:grid;grid-template-columns:minmax(0,1fr);gap:6px;margin-top:11mm}
.sigs .sigline{height:12mm;gap:14px}.sigs .sigline span{white-space:nowrap}
.sigs .sigline img{height:16mm;width:auto;min-width:0;flex:0 1 auto;max-width:none;max-height:none;margin-bottom:0;
object-fit:contain;object-position:left bottom;mix-blend-mode:multiply}
.sigs .small{font-size:10.5px;color:var(--fg-3)}
.sigs .name{font-size:11px;font-weight:500}.sigs .name span{font-weight:400;color:var(--fg-3)}
.ok{color:var(--ok);font-weight:600}.bad{color:var(--bad);font-weight:600}
@media print{.sheets{gap:0}.sheet{box-shadow:none;border-radius:0;break-after:page}}
@media screen and (max-width:820px){.sheet{zoom:.9}}
@media screen and (max-width:730px){.sheet{zoom:.8}}
@media screen and (max-width:650px){.sheet{zoom:.7}}
@media screen and (max-width:570px){.sheet{zoom:.6}}
@media screen and (max-width:490px){.sheet{zoom:.5}}
@media screen and (max-width:410px){.sheet{zoom:.45}}
@media screen and (max-width:370px){.sheet{zoom:.4}}
"""

@dataclass
class Line:
    """Eine Position, wie sie auf dem Papier steht."""
    qty: str
    name: str
    sub: str = ""
    price: str = ""
    amount: str = ""


@dataclass
class Payslip:
    """Der Schweizer Zahlteil (QR-Rechnung) – fertig gelesen aus ``qrbill``."""
    iban: str
    creditor: list[str]
    debtor: list[str]
    reference: str
    currency: str
    amount: str
    info: str
    qr_svg: str


@dataclass
class Agb:
    """**Der eine Satz zu den AGB** (nur die Offerte, Inhaber 20.12.2026): welche Fassung gilt und wo
    man sie liest – die AGB gelten nur, wenn der Kunde sie vor dem Vertrag kennen konnte."""
    day: str
    url: str
    #: Die AGB stammen aus unserer Vorlage: ihre Ziffer 13 ist die Haftung – dann sagt es der Satz.
    liability: bool = False


@dataclass
class Doc:
    """**Ein Dokument** – alles, was auf seinem Papier steht, schon als Text."""
    word: str
    number: str
    to: list[str]
    #: Was im Feld rechts neben der Anschrift steht – ohne Nummer und Datum (die stehen im Kopf); **reiner Text**,
    #: die Vorlage setzt ihn maskiert ein (``escape``) – wer Angaben baut, maskiert nie selbst.
    facts: list[tuple[str, str]]
    #: Der Tag des Papiers – im Kopf jeder Seite neben der Nummer.
    day: str = ""
    #: **Der rote Faden** – zuoberst in den Fakten, fett, dann eine feine Linie (B1): der Auftrag und der
    #: Bezug (Wort, Nummer), z. B. ``[("Auftrag", "100000206"), ("Offerte", "100000210")]``; auf einer
    #: Folgeseite steht der Auftrag im Kopf neben Nummer und Datum.
    refs: list[tuple[str, str]] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    currency: str = "CHF"
    #: Netto, je Satz eine Zeile, dazu Pflichtsätze (Export, Reverse Charge).
    sums: list[tuple[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    total: str = ""
    #: Das Wort vor dem Total, schon in der Sprache des Papiers – leer: «Total».
    total_label: str = ""
    #: Eigene Köpfe der zwei Preisspalten – die Proforma-Rechnung zeigt Werte für den Zoll (E5b-2, A4).
    #: Schon in der Sprache des Papiers – leer: «Einzelpreis» und «Gesamtpreis» (die Währung steht beim Total).
    columns: Optional[tuple[str, str]] = None
    #: Unter dem Total: was schon bezahlt ist (Vorauszahlung, R65) – Zeilen (Text, Betrag) …
    received: list[tuple[str, str]] = field(default_factory=list)
    #: … und was danach noch zu bezahlen ist (leer = keine Zeile).
    rest: str = ""
    terms: list[tuple[str, str]] = field(default_factory=list)
    #: Was nach den Konditionen steht – Annahme, Zahlungen, Storno, Mahntext (HTML).
    after: str = ""
    payslip: Optional[Payslip] = None
    #: Absender in der Fusszeile – eine Zeile; als Liste getrennt mit dem Strich (``joined``).
    sender: str | list[str] = ""
    #: Der Satz zu den AGB (nur die Offerte) – ``None`` heisst «keiner».
    agb: Optional[Agb] = None
    #: Statt der Positionen nur ein Text (Mahnung, Stornierung ohne Rechnung).
    letter: str = ""
    #: Die Art des Papiers als fette erste Zeile über den Positionen bzw. dem Text (B2) – Text, kein HTML.
    lead: str = ""
    #: Die Nummer ist die des Dokuments – erst nach dem Ablegen bekannt, eingesetzt beim Zeigen
    #: (``NR_MARK``, ``signing.signed_html``): die Lohnabrechnung.
    numbered: bool = False


def render(doc: Doc) -> str:
    """►►► **Das Dokument als eigenständiges HTML** – Seite 1, angehängt wird nichts. ◄◄◄ Der
    Zahlteil steht am Fuss von Seite 1; reicht der Platz dort nicht, auf einer eigenen Seite gleich
    danach – nie geteilt (``_slip_fits``)."""
    apart = doc.payslip is not None and not _slip_fits(doc)
    pages = 1 + apart
    first = _first_page(doc, pages, slip=not apart)
    if apart and doc.payslip is not None:
        thread = [f"{a} {b}" for a, b in doc.refs[:1]]
        meta = joined([f"{say('Nr.')} {doc.number}" if doc.number else "", doc.day, *thread])
        first += (f'<section class="sheet">{_head(doc.word, meta)}'
                  f'{_foot(doc.sender, 2, pages)}{_slip(doc.payslip)}</section>')
    return _html(f"{doc.word} {doc.number}".strip(), first)


def standalone(text: legal.Text, *, sender: str | list[str]) -> str:
    """**Ein Rechtstext für sich** – die Seiten ``/agb``, ``/datenschutz``, ``/impressum``:
    dieselbe Vorlage, dieselben A4-Seiten wie hinter einem Beleg."""
    chunks = _legal_chunks(text)
    with tongue.speaking(text.lang):
        sheets = "".join(_legal_sheet(text, chunk, sender=sender, page=i + 1, of=len(chunks))
                         for i, chunk in enumerate(chunks))
        return _html(text.title, sheets)


#: ►►► **Wo eine Unterschrift hinkommt** – im eingefrorenen Papier steht diese Marke; gezeigt
#: wird sie ersetzt durch die Unterschrift, sobald es eine gibt (``signing.signed_html``).
#: Das Papier selbst ändert sich nie. ◄◄◄
SIG_MARK = "<!--sig:{}-->"
_SIG_FOUND = re.compile(r"<!--sig:(\d+)-->")


def signers_on(html: str) -> list[int]:
    """►►► **Wer auf dem Papier unterschreiben soll** – die Objektnummern der Marken
    (``SIG_MARK``), in ihrer Reihenfolge. ◄◄◄ Die Blöcke auf dem Papier SIND die Liste: «Senden»
    schlägt genau diese Personen vor; eine zweite Liste daneben gibt es nicht."""
    return list(dict.fromkeys(int(x) for x in _SIG_FOUND.findall(html or "")))
#: ►►► **Wo die Nummer hinkommt** – ein verfasstes Papier entsteht im Entwurf, die Nummer erst mit
#: der Freigabe. Gezeigt wird die Marke ersetzt durch «Nr. 100000149» und den Strich (``numbered``);
#: die Datei bleibt dieselbe (dieselbe Datei = dasselbe Dokument). ◄◄◄
NR_MARK = "<!--nr-->"


#: ►►► **Der Trenner – EINE Stelle** (Inhaber 20.12.2026): ein senkrechter Strich als Haarlinie, so
#: hoch wie die Schrift – im Kopf (Nummer | Datum, der rote Faden), in der Fusszeile, über den
#: Unterschriften und an der Nummer eines verfassten Papiers. Nie ein Punkt «·». ◄◄◄
#: Die Form steht am Strich selbst (nicht im Stil des Papiers): so trägt ihn auch ein früher
#: eingefrorenes Papier, in das die Nummer erst beim Zeigen kommt (``signing.signed_html``).
SEP = ('<span class="sep" aria-hidden="true" style="display:inline-block;width:0;height:.95em;'
       'border-left:1px solid #A3A5AA;margin:0 .75em;vertical-align:-.14em"></span>')


def joined(parts: list[str]) -> str:
    """Teile nebeneinander, getrennt mit dem Strich – maskiert; was leer ist, fällt weg."""
    return SEP.join(escape(x) for x in parts if x)


_LANG_OF = re.compile(r'<html lang="([a-z]{2})')
#: So beginnt jedes Papier aus dieser Vorlage (``_html``).
_OPENING = '<!doctype html><html lang="'


def language_of(html: str) -> str:
    """Die Sprache eines Papiers, wie sie eingefroren ist (``_html``) – ohne Angabe Deutsch."""
    found = _LANG_OF.search(html[:200])
    return tongue.of(found.group(1) if found else None)


def written_in(raw: bytes) -> Optional[str]:
    """Die Sprache einer Datei, wenn sie ein Papier aus dieser Vorlage ist – sonst ``None`` (niemand weiss sie)."""
    if not raw.startswith(_OPENING.encode()):
        return None
    return language_of(raw[:200].decode("utf-8", "replace"))


def numbered(number: str) -> str:
    """Was an die Stelle von ``NR_MARK`` kommt: «Nr. 100000149» und der Strich vor dem Datum."""
    return f"{escape(say('Nr.'))} {escape(number)}{SEP}"


@dataclass
class Sign:
    """**Wer unterschreibt** – die Person (Objektnummer, Name), wofür (``party``, z. B.
    «Arbeitgeberin»), für welche Firma (``firm``) und in welcher Funktion."""
    object_id: int
    name: str
    party: str = ""
    firm: str = ""
    function: str = ""


@dataclass
class Writing:
    """**Ein verfasstes Papier** – dieselbe Form wie ein Rechtstext (Wort, Titel, Datum,
    Einleitung, Abschnitte), dazu wer unterschreibt."""
    word: str
    title: str
    day: str
    intro: list[str] = field(default_factory=list)
    sections: list = field(default_factory=list)
    date_label: str = "Datum"
    signers: list[Sign] = field(default_factory=list)


def written(w: Writing, *, sender: str | list[str], signers: list[Sign]) -> str:
    """►►► **Ein verfasstes Dokument** – Vertrag, Bestätigung, Brief: dieselbe Vorlage, echte
    A4-Seiten, **auf jeder Seite derselbe Kopf** (das Wort, das Logo, Nummer und Datum); am Ende
    je Unterzeichner ein Block: wofür, Datum und Unterschrift auf einer Linie, Name, Funktion. ◄◄◄"""
    # Ohne Überschrift (Inhaber 09.12.2026): der Abstand trennt die Blöcke vom Text, wie in jedem Vertrag.
    sig = legal.Section(title="", blocks=[("sig", str(i)) for i in range(len(signers))])
    text = Writing(word=w.word, title=w.title, day=w.day, intro=list(w.intro),
                   sections=[*w.sections, *([sig] if signers else [])], signers=list(signers))
    chunks = _legal_chunks(text)
    sheets = "".join(_legal_sheet(text, chunk, sender=sender, page=i + 1, of=len(chunks))
                     for i, chunk in enumerate(chunks))
    return _html(w.title, sheets)


def _sign(s: Sign) -> str:
    """Ein Unterschriftsblock (Inhaber 07.12.2026): oben wofür und für welche Firma, darunter EINE
    Linie für Datum und Unterschrift (kein Ort) – die Marke steht auf der Linie; online unterschrieben
    steht dort das Datum in einer Zeile, dann die Unterschrift (``signing.signed_html``)."""
    role = f'{SEP}<span>{escape(s.function)}</span>' if s.function else ""
    # Die Zeile steht in jedem Block, auch leer – so liegen alle Linien auf einer Höhe.
    return (f'<div><div class="who">{joined([s.party, s.firm])}</div>'
            f'<div class="row"><div class="sigline">{SIG_MARK.format(s.object_id)}</div>'
            f'<div class="small">{escape(say('Datum, Unterschrift'))}</div><div class="name">{escape(s.name)}{role}</div></div></div>')


def _html(title: str, sheets: str) -> str:
    return (f'{_OPENING}{tongue.current()}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(title)}</title>{_FONTS}<style>{_STYLE}</style></head>'
            f'<body><div class="sheets">{sheets}</div></body></html>')


WORD_PX = 56     # die Grösse des Worts im Kopf
WORD_FITS = 19   # so viele Zeichen passen in dieser Grösse neben das Logo
_WORD_ROOM = 478  # Platz für das Wort: die Breite des Texts ohne Logo und Abstand


def _head(word: str, meta: str) -> str:
    """►►► **Der Kopf jeder Seite jedes Papiers** (Inhaber 07.12.2026: der Kopf des verfassten
    Papiers gilt für alle) – das Wort gross und blass, das Logo rechts, darunter auf einer Haarlinie
    EINE Zeile (Nummer | Datum, bei einem Rechtstext «Gültig ab …»). ◄◄◄ Der rote Faden steht nicht
    hier, sondern zuoberst in den Fakten (B1, ``_refs``). ``meta`` ist fertiges HTML (eine Marke darf
    darin stehen, ``NR_MARK``)."""
    # **Eine Grösse für jedes Papier** (56 px – «Auftragsbestätigung», das längste Wort eines
    # Belegs, passt neben das Logo); nur ein längeres Wort eines verfassten Papiers wird im
    # Verhältnis kleiner, nie abgeschnitten.
    size = WORD_PX if len(word) <= WORD_FITS else max(28, min(
        WORD_PX * WORD_FITS // len(word), int(_WORD_ROOM / (_width(word, 1, 600) - .045 * len(word)))))
    return (f'<div class="top"><div class="word" aria-hidden="true" '
            f'style="--size:{size}px">{escape(word)}</div>'
            f'<img class="logo" alt="INEXXIO" src="data:image/svg+xml;base64,{_LOGO[tongue.current()]}"></div>'
            f'<p class="meta num">{meta}</p>')


def _refs(refs: Optional[list[tuple[str, str]]], more: bool) -> str:
    """►► **Der rote Faden in den Fakten** (B1) – je Bezug eine fette Zeile (Wort, Nummer), darunter
    eine feine Linie, wenn weitere Fakten folgen; leer ohne Bezug. ◄◄"""
    if not refs:
        return ""
    rows = "".join(f'<span class="ref">{escape(a)}</span><span class="ref num">{escape(b)}</span>'
                   for a, b in refs)
    return rows + ('<span class="refline"></span>' if more else "")


def _nr_day(number: str, day: str) -> str:
    """Die Zeile im Kopf: «Nr. 100000167-1 | 07.12.2026» – was fehlt, fällt weg."""
    return joined([f"{say('Nr.')} {number}" if number else "", day])


def _foot(sender: str | list[str], page: int, of: int) -> str:
    line = joined(sender) if isinstance(sender, list) else escape(sender)
    return (f'<div class="foot"><div><span>{line}</span>'
            f'<span>{escape(say("Seite {page} von {of}", page=page, of=of))}</span></div></div>')


def _fact(word: str, value: str, room: float) -> str:
    """Eine Angabe in den Fakten, in einer Zeile; was breiter ist als der Platz, bricht um, statt am Rand abgeschnitten zu sein."""
    num = " num" if _width(value, 12.5, 400) <= room else ""
    return f'<span class="lbl">{escape(word)}</span><span class="fact{num}">{escape(value)}</span>'


def _fact_room(doc: Doc) -> float:
    """Wie breit ein Wert der Fakten sein darf: die rechte Spalte ohne die Wörter davor."""
    return _FACTS_W - 14 - max((_width(a, 10.5, 400) for a, _ in doc.facts), default=0)


def addressee_of(html: str) -> list[str]:
    """Die Anschrift auf einem Papier dieser Vorlage – Zeile für Zeile, wie sie eingefroren ist (``_first_page``)."""
    found = re.search(r'<div class="to">(.*?)</div>', html, re.S)
    return [unescape(x) for x in found.group(1).split("<br>") if x] if found else []


def _first_page(doc: Doc, pages: int, *, slip: bool = True, body: str = "") -> str:
    """Seite 1; ``body`` statt der Positionen (``a4_flow``: Tabellen über mehrere Seiten)."""
    room = _fact_room(doc)
    facts = _refs(doc.refs, bool(doc.facts)) + "".join(_fact(a, b, room) for a, b in doc.facts)
    to = "<br>".join(escape(x) for x in doc.to if x)
    if not body:
        body = _letter(doc) if doc.letter or (doc.lead and not doc.lines) else _positions(doc)
    terms = ""
    if doc.terms:
        cells = "".join(f'<div><div class="lbl">{escape(a)}</div><div class="v">{escape(b)}'
                        f'</div></div>' for a, b in doc.terms)
        terms = (f'<div class="terms" style="grid-template-columns:repeat({len(doc.terms)},'
                 f'1fr)">{cells}</div>')
    meta = f"{NR_MARK}{escape(doc.day)}" if doc.numbered else _nr_day(doc.number, doc.day)
    return (f'<section class="sheet">{_head(doc.word, meta)}'
            f'<div class="head"><div class="to">{to}</div><div class="facts">{facts}</div>'
            f'</div>{body}{terms}{doc.after}{_agb_line(doc.agb)}{_foot(doc.sender, 1, pages)}'
            f'{_slip(doc.payslip) if doc.payslip and slip else ""}</section>')


def _agb_line(agb: Optional[Agb]) -> str:
    """Der eine Satz zu den AGB – mit Fassung und Link (die Adresse steht ausgeschrieben, so liest
    man sie auch auf Papier)."""
    if agb is None:
        return ""
    shown = re.sub(r"^https?://", "", agb.url)
    limit = f". {escape(say('Unsere Haftung ist begrenzt (AGB Ziffer 13).'))}" if agb.liability else ""
    said = say("Es gelten unsere Allgemeinen Geschäftsbedingungen (Fassung vom {day}):", day=agb.day)
    return (f'<p class="agbline">{escape(said)} <a href="{escape(agb.url)}" target="_blank" rel="noopener">'
            f'{escape(shown)}</a>{limit}</p>')


def _lead(doc: Doc) -> str:
    """Die Art als fette erste Zeile (B2) – leer ohne."""
    return f'<p class="lead">{escape(doc.lead)}</p>' if doc.lead else ""


def _letter(doc: Doc) -> str:
    text = f'<div class="after" style="margin-top:14mm">{doc.letter}</div>' if doc.letter else ""
    return _lead(doc) + text + (_sums(doc) if doc.total else "")


def _positions(doc: Doc) -> str:
    price, amount = ([f"{x} {doc.currency}" for x in doc.columns] if doc.columns
                     else [say("Einzelpreis"), say("Gesamtpreis")])
    th = (f'<th class="lbl">{escape(say("Pos."))}</th><th class="lbl">{escape(say("Menge"))}</th>'
          f'<th class="lbl">{escape(say("Bezeichnung"))}</th><th class="lbl r">{escape(price)}</th>'
          f'<th class="lbl r">{escape(amount)}</th>')
    rows = "".join(
        f'<tr><td class="num" style="color:var(--fg-3)">{i + 1}</td>'
        f'<td class="num">{escape(ln.qty)}</td>'
        f'<td class="t"><div style="font-weight:500">{escape(ln.name)}</div>'
        + (f'<div class="sub">{ln.sub}</div>' if ln.sub else "")
        + f'</td><td class="r num">{escape(ln.price)}</td>'
        f'<td class="r num">{escape(ln.amount)}</td></tr>'
        for i, ln in enumerate(doc.lines))
    return (_lead(doc) + f'<table class="pos"><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table>'
            + _sums(doc))


def _sums(doc: Doc) -> str:
    rows = "".join(f'<span class="k">{escape(a)}</span><span class="v num">{escape(b)}</span>'
                   for a, b in doc.sums)
    notes = "".join(f'<span class="note">{escape(n)}</span>' for n in doc.notes)
    paid = "".join(f'<span class="k">{escape(a)}</span><span class="v num">{escape(b)}</span>'
                   for a, b in doc.received)
    rest = (f'<div class="tot"><span>{escape(say("Noch zu bezahlen"))} {escape(doc.currency)}</span>'
            f'<span>{escape(doc.rest)}</span></div>' if doc.rest else "")
    # Das Total ist EINE Zeile über die ganze Breite – die Linie darüber läuft durch.
    return (f'<div class="sum num">{rows}<div class="tot"><span>{escape(doc.total_label or say("Total"))} '
            f'{escape(doc.currency)}</span><span>{escape(doc.total)}</span></div>'
            f'{paid}{rest}{notes}</div>')


#: ►►► **Der Schweizer Zahlteil, wie überall in der Schweiz** – die Masse und Schriften der
#: Implementation Guidelines QR-Rechnung (SIX, Kapitel «Gestaltung») und des Style Guide. ◄◄◄
#: 210 × 105 mm am Fuss der A4-Seite: links der Empfangsschein (62 mm), rechts der Zahlteil
#: (148 mm), Ränder 5 mm. Abschnitte (ab Oberkante): Titel 7 mm, dann Angaben 56 mm, Betrag ab
#: 68 mm, Annahmestelle ab 82 mm; im Zahlteil der Code 46 × 46 mm ab 17 mm, die Angaben ab
#: 118 mm (87 mm breit). Nur Arial, Helvetica oder Liberation Sans, schwarz, nicht kursiv;
#: Titel 11 pt fett, Überschriften 8 pt (Empfangsschein 6 pt) fett, Werte 10 pt (8 pt). Als PDF
#: gibt es keine Perforation – darum Linien mit Schere und «Vor der Einzahlung abzutrennen».

#: Die Schere auf der Trennlinie – gezeichnet, nicht aus einer Schrift (die fehlt sonst still).
_SCISSORS = ('<svg class="sc {}" viewBox="0 0 24 24" fill="none" stroke="#000" stroke-width="1.6" '
             'stroke-linecap="round" aria-hidden="true"><circle cx="6" cy="6" r="3"/>'
             '<circle cx="6" cy="18" r="3"/><path d="M8.1 8.1 20 20M8.1 15.9 20 4"/></svg>')


def _blank(w: float, h: float) -> str:
    """Das leere Feld mit Eckmarken (Strich 0.75 pt, 3 mm lang) – hier schreibt der Zahlende von Hand."""
    a, s = 3, 0.13
    d = (f"M{s} {a}V{s}H{a} M{w - a} {s}H{w - s}V{a} M{w - s} {h - a}V{h - s}H{w - a} "
         f"M{a} {h - s}H{s}V{h - a}")
    return (f'<svg class="blank" style="width:{w}mm;height:{h}mm" viewBox="0 0 {w} {h}" '
            f'aria-hidden="true"><path d="{d}" fill="none" stroke="#000" stroke-width=".26"/></svg>')


def _block(head: str, lines: list[str], first: bool = False) -> str:
    rows = "".join(f'<div class="v">{escape(x)}</div>' for x in lines if x)
    return f'<div class="k{"" if first else " gap"}">{escape(head)}</div>{rows}'


def _slip(p: Payslip) -> str:
    """►►► **Der Zahlteil** – Empfangsschein und Zahlteil mit dem Swiss QR Code, in den Wörtern der Guidelines. ◄◄◄
    Ohne Zahlenden steht «Zahlbar durch (Name/Adresse)» mit leerem Feld (65 × 25 mm, im
    Empfangsschein 52 × 20 mm)."""
    cred, ref = [p.iban, *p.creditor], [p.reference] if p.reference else []
    if p.debtor:
        debt_r = debt_p = _block(say("Zahlbar durch"), p.debtor)
    else:
        debt_r = f'<div class="k gap">{escape(say("Zahlbar durch (Name/Adresse)"))}</div>{_blank(52, 20)}'
        debt_p = f'<div class="k gap">{escape(say("Zahlbar durch (Name/Adresse)"))}</div>{_blank(65, 25)}'
    money = (f'<div class="amt"><div><div class="k">{escape(say("Währung"))}</div><div class="v">'
             f'{escape(p.currency)}</div></div><div><div class="k">{escape(say("Betrag"))}</div>'
             f'<div class="v">{escape(p.amount)}</div></div></div>')
    receipt = (f'<div class="rc"><div class="t">{escape(say("Empfangsschein"))}</div><div class="inf">'
               f'{_block(say("Konto / Zahlbar an"), cred, True)}'
               f'{_block(say("Referenz"), ref) if ref else ""}{debt_r}</div>{money}'
               f'<div class="acc">{escape(say("Annahmestelle"))}</div></div>')
    info = (f'<div class="pi">{_block(say("Konto / Zahlbar an"), cred, True)}'
            f'{_block(say("Referenz"), ref) if ref else ""}'
            f'{_block(say("Zusätzliche Informationen"), [p.info]) if p.info else ""}{debt_p}</div>')
    return (f'<div class="slip"><div class="cut">{escape(say("Vor der Einzahlung abzutrennen"))}</div>'
            f'<div class="hl"></div><div class="vl"></div>{_SCISSORS.format("sch")}{_SCISSORS.format("scv")}{receipt}'
            f'<div class="pp"><div class="t">{escape(say("Zahlteil"))}</div><div class="qr">{p.qr_svg}</div>'
            f'{money}</div>{info}</div>')


#: ►►► **Seiten wie auf Papier** – jedes Blatt ist eine A4-Seite, der Druck ergibt genau
#: so viele Seiten, wie «Seite x von n» sagt. ◄◄◄ Verteilt wird auf dem Server, und zwar
#: **gerechnet, nicht geschätzt**: jede Zeile mit den Breiten der Schrift, wie der Browser sie
#: zeichnet (``assets/fonts/inter-widths.json``, gemessen von ``scripts/inter_widths.mjs``),
#: umbrochen nur an Leerzeichen (der Browser darf auch nach einem Bindestrich – er braucht also
#: nie mehr Zeilen als gerechnet). Ein Absatz wird nie geteilt, ein Titel nie von seinem ersten
#: Absatz getrennt, die Unterschriften bleiben beisammen. Masse in px bei 96 dpi, aus ``_STYLE``.
_WIDTHS = {int(k): v for k, v in json.loads((_ASSETS / "fonts" / "inter-widths.json").read_text()).items()}
_TEXT_W = 642.5           # Breite des Texts: 210 mm − 2 × 20 mm Rand
_FACTS_W = 272            # Breite der Spalte der Fakten: der Text ohne die 98 mm der Anschrift
_BULLET = 18              # Einzug einer Aufzählung (``.legal ul``)
#: Je Art: Schriftgrösse, Gewicht, Zeilenhöhe, Abstand davor (``.legal p`` · ``.intro p`` · ``h3``).
_TYPE = {"p": (12, 400, 18.6, 4), "li": (12, 400, 18.6, 4), "row": (12, 400, 18.6, 7), "sum": (12, 600, 18.6, 7),
         "intro": (12.5, 400, 19.375, 4), "h3": (13, 600, 18.85, 16), "title": (17, 600, 22.1, 23)}
_PAGE_BODY = 815          # Platz für Text je Seite (unter Kopf und Nummer, über dem Fuss, eine Zeile Reserve)
_SIGN_TOP, _SIGN_ROW, _SIGN_GAP = 46, 146, 38   # Unterschriften: Abstand davor (12 mm), je Reihe (zwei nebeneinander), dazwischen – im Browser gemessen


def _width(text: str, size: float, weight: int) -> float:
    em = _WIDTHS[weight]
    return size * sum(em.get(ch, 0.95) for ch in text)     # unbekannt: breit wie «M» und mehr


def _cells(kind: str, text: str) -> str:
    """Eine Zeile mit Beträgen (Bilanz, Erfolgsrechnung): Wort und je Spalte ein Betrag, im Text mit Tabulator getrennt."""
    word, *amounts = text.split("\t")
    return (f'<div class="money {kind}"><span>{escape(word)}</span>'
            + "".join(f"<b>{escape(a)}</b>" for a in amounts) + "</div>")


def _lines(text: str, size: float, weight: int, room: float) -> int:
    """Wie viele Zeilen der Browser braucht – umbrochen an Leerzeichen, ein zu langes Wort allein."""
    space, lines, used = _width(" ", size, weight), 1, 0.0
    for word in text.split():
        w = _width(word, size, weight)
        if used and used + space + w > room:
            lines, used = lines + 1, 0.0
        used = w if not used else used + space + w
        while used > room:                                  # ein Wort breiter als die Zeile
            lines, used = lines + 1, used - room
    return lines


def _height(kind: str, text: str) -> float:
    size, weight, line, gap = _TYPE[kind]
    if kind in ("row", "sum"):
        text, room = text.split("\t")[0], _TEXT_W - 95 * text.count("\t")
    else:
        room = _TEXT_W - (_BULLET if kind == "li" else 0)
    return gap + _lines(text, size, weight, room) * line


#: Seite 1 mit Zahlteil: der Inhalt endet spätestens hier (px ab Oberkante des Blatts) – darunter
#: Fusszeile (63), Abstand (6 mm) und der Zahlteil (105 mm); im Browser gemessen.
_SLIP_ROOM = 640
_HEAD_TOP, _NAME_W = 200, 300     # wo die Anschrift beginnt · Breite der Spalte «Bezeichnung» (knapp)


def _plain(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", re.sub(r"<br\s*/?>|</p>|</div>", "\n", html))


def _slip_fits(doc: Doc) -> bool:
    """**Passt der Zahlteil unter den Inhalt von Seite 1?** – gerechnet wie die Seiten eines
    Rechtstexts (``_lines``), mit einer Zeile Reserve; im Zweifel eine eigene Seite."""
    facts = (len(doc.refs) + len(doc.facts)) * 24.5 + (9 if doc.refs and doc.facts else 0)
    y = _HEAD_TOP + max(len([x for x in doc.to if x]) * 21, facts)
    if doc.lead:
        y += 53 + _lines(doc.lead, 13, 600, _TEXT_W) * 18.85 - 30
    if doc.letter:
        y += 53 + sum(_lines(t, 13, 400, _TEXT_W) * 18.85 for t in _plain(doc.letter).split("\n"))
    elif doc.lead and not doc.lines:
        y += 49                       # die Summe 6 mm unter der Zeile statt der Tabelle
    else:
        y += 53 + 26 + sum(23 + _lines(ln.name, 13, 600, _NAME_W) * 18.85
                           + (_lines(_plain(ln.sub), 11.5, 400, _NAME_W) * 16.7 if ln.sub else 0)
                           for ln in doc.lines)
    if doc.total:
        y += 4 + 12 + (len(doc.sums) + len(doc.received)) * 24.85 + 37.25 + sum(
            6 + _lines(n, 11, 400, 300) * 16 for n in doc.notes)
        y += 37.25 if doc.rest else 0
    y += (45.4 + 40) if doc.terms else 0
    y += (14 + 2 * 16.7) if doc.agb is not None else 0
    if doc.after:
        y += 22 + sum(_lines(t, 13, 400, _TEXT_W) * 18.85
                      for t in _plain(doc.after).split("\n") if t.strip())
    return y + 19 <= _SLIP_ROOM


def _legal_blocks(text: legal.Text) -> list[list[tuple[str, str]]]:
    """Die Bausteine in Gruppen, die zusammenbleiben: Titel + erster Absatz, dann je Absatz."""
    groups: list[list[tuple[str, str]]] = [[("intro", t)] for t in text.intro]
    if isinstance(text, Writing) and text.title.strip():     # der Titel eines verfassten Papiers
        groups.insert(0, [("title", text.title)])
    for sec in text.sections:
        blocks = sec.blocks or [("p", "")]
        if blocks[0][0] == "sig":          # die Unterschriften bleiben beisammen
            groups.append([*([("h3", sec.title)] if sec.title else []), *blocks])
            continue
        groups.append([("h3", sec.title), blocks[0]])
        groups.extend([b] for b in blocks[1:])
    return groups


def _need(group: list[tuple[str, str]]) -> float:
    signs = sum(1 for k, _ in group if k == "sig")
    rest = sum(_height(k, t) for k, t in group if k != "sig")
    rows = -(-signs // 2)
    return rest + (_SIGN_TOP + rows * _SIGN_ROW + (rows - 1) * _SIGN_GAP if rows else 0)


def _legal_chunks(text: legal.Text) -> list[list[tuple[str, str]]]:
    """Die Bausteine auf A4-Seiten verteilt – nie leer, mindestens eine Seite; jede Seite trägt
    denselben Kopf."""
    pages: list[list[tuple[str, str]]] = [[]]
    room = _PAGE_BODY
    for group in _legal_blocks(text):
        need = _need(group)
        if need > room and pages[-1]:
            pages.append([])
            room = _PAGE_BODY
        pages[-1].extend(group)
        room -= need
    return pages


def _legal_sheet(text: legal.Text, chunk: list[tuple[str, str]], *, sender: str | list[str],
                 page: int, of: int) -> str:
    """Eine A4-Seite eines Rechtstexts oder verfassten Papiers (``Writing``) – der Kopf (``_head``),
    der Text, die Fusszeile."""
    paper = isinstance(text, Writing)
    body, items, intro, signs, title = "", "", "", "", ""
    for kind, t in chunk:
        if kind != "sig" and signs:
            body, signs = body + f'<div class="sigs">{signs}</div>', ""
        if kind != "li" and items:
            body, items = body + f"<ul>{items}</ul>", ""
        if kind == "title":
            title = f'<h2 class="ptitle">{escape(t)}</h2>'
        elif kind == "intro":
            intro += f"<p>{escape(t)}</p>"
        elif kind == "h3" and t:
            body += f"<h3>{escape(t)}</h3>"
        elif kind == "li":
            items += f"<li>{escape(t)}</li>"
        elif kind in ("row", "sum"):
            body += _cells(kind, t)
        elif kind == "sig" and isinstance(text, Writing):
            signs += _sign(text.signers[int(t)])
        elif t:
            body += f"<p>{escape(t)}</p>"
    if items:
        body += f"<ul>{items}</ul>"
    if signs:
        body += f'<div class="sigs">{signs}</div>'
    # Jede Seite trägt denselben Kopf: ein verfasstes Papier Nummer und Datum, ein Rechtstext
    # seine Gültigkeit.
    meta = (f"{NR_MARK}{escape(text.day)}" if paper
            else f"{escape(text.date_label)} {escape(text.day)}")
    intro = (f'<div class="intro" style="margin-top:{"2mm" if title else "6mm"}">{intro}</div>'
             if intro else "")
    return (f'<section class="sheet legal a4{" paper" if paper else ""}">{_head(text.word, meta)}'
            f'{title}{intro}<div style="margin-top:2mm">{body}</div>'
            f'{_foot(sender, page, of)}</section>')
