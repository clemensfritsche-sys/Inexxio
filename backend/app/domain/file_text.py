"""►►► **Was in einer Datei steht – als Text, ohne KI und ohne Bibliothek.** ◄◄◄

Die KI liest PDF, Bilder und Text selbst. Alles andere bekommt sie als Text von hier: Excel, Word, PowerPoint und
LibreOffice (ein ZIP mit XML), E-Mails (``.eml``), Zeichnungen (DXF: Texte und Masse), 3D-Modelle (``step.summary``) und bei einem ZIP
die Liste der Dateien. Was hier keinen Text ergibt (``None``), tippt der Mensch.

**Eine fremde Datei darf den Dienst nie lahmlegen**: gelesen wird stückweise, höchstens ``MAX_BYTES`` ausgepackt
und ``MAX_CHARS`` Text; ein XML mit eigenen Definitionen (DOCTYPE) wird nicht gelesen – Office schreibt nie eines."""

from __future__ import annotations

import io
import re
import zipfile
from datetime import datetime, timedelta
from email import message_from_bytes, policy
from html import unescape
from typing import Callable, Iterator, Optional
from xml.etree import ElementTree as ET

from . import step

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
ODF = "application/vnd.oasis.opendocument."
ZIP, HEIC, DXF, EML = "application/zip", "image/heic", "image/vnd.dxf", "message/rfc822"
MP4, MOV = "video/mp4", "video/quicktime"
#: Die Marke eines Videos (ISO-Datei, Byte 8 bis 11). M4A, AVIF und HEIC tragen eine eigene.
_BRANDS = {**dict.fromkeys((b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ", b"dash"), MP4),
           b"qt  ": MOV}

MAX_CHARS = 60_000
#: So viel einer Datei wird höchstens ausgepackt – ein kleines ZIP kann Gigabytes enthalten.
MAX_BYTES = 10 * 1024 * 1024
MAX_PARTS = 60
#: So viele Spalten einer Tabelle behalten ihren Platz.
MAX_COLS = 60
CUT = "\n[Hier abgeschnitten – die Datei enthält mehr.]"

_DXF = re.compile(rb"\s*(?:999\r?\n[^\n]*\n\s*)*0\r?\n\s*SECTION\r?\n")


# ─── Die Sorte ─────────────────────────────────────────────────────────────────────────

def kind(raw: bytes) -> Optional[str]:
    """►► **Die Sorte am Inhalt** ◄◄ – nicht am Dateinamen, und nicht an dem, was der Absender behauptet (über MCP
    kommt eine Excel-Datei oft als «unbekannt»). ``None``: hier nicht erkannt."""
    if step.is_step(raw):
        return step.MIME
    if raw[4:8] == b"ftyp" and raw[8:12] in (b"heic", b"heix", b"hevc", b"mif1", b"msf1", b"heim", b"heis"):
        return HEIC
    if raw[4:8] == b"ftyp" and raw[8:12] in _BRANDS:
        return _BRANDS[raw[8:12]]
    if raw[:4] == b"PK\x03\x04":
        return _zip_kind(raw)
    return DXF if _DXF.match(raw[:4000]) else None


def _zip_kind(raw: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = set(z.namelist())
            for part, mime in (("xl/workbook.xml", XLSX), ("word/document.xml", DOCX), ("ppt/presentation.xml", PPTX)):
                if part in names:
                    return mime
            if "mimetype" in names:
                with z.open("mimetype") as f:
                    said = f.read(100).decode("ascii", "replace").strip()
                if said.startswith(ODF):
                    return said
    except Exception:       # noqa: BLE001 – eine beschädigte Datei wirft alles Mögliche (zlib, lzma, struct …)
        pass
    return ZIP


def sniff(raw: bytes, mime: str) -> str:
    """►►► **Die Sorte einer Datei – am Inhalt, und erst wenn der nichts sagt, an der Angabe des Absenders.** ◄◄◄
    Jede Datei von aussen geht hier durch: abgelegt (``attachments.store_raw``) und aus einer Mail geöffnet
    (``mailbox._file``). Behörden und Kassen schicken ein PDF oft als «unbekannte Datei»; geglaubt bliebe die Vorschau leer."""
    if raw[:200].lstrip(b"\xef\xbb\xbf \t\r\n\x00").startswith(b"%PDF-"):       # manche setzen Leerzeichen davor
        return "application/pdf"
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    said = (mime or "").split(";")[0].strip().lower()[:100] or "application/octet-stream"
    found = kind(raw)
    # Eine Tonaufnahme steckt oft in derselben Hülle wie ein Video – sagt der Absender Ton, ist es Ton.
    if said.startswith("audio/") and found in (MP4, MOV):
        return said
    # Ein ZIP kann auch etwas Genaueres sein (3MF …) – dann gilt, was der Absender sagt.
    if found and (found != ZIP or said in _VAGUE):
        return found
    if said in _VAGUE and is_text(raw):
        return "text/plain"
    return said


#: Was ein Absender sagt, wenn er es nicht genau weiss – Windows meldet ein ZIP so und eine CSV als Excel.
_VAGUE = {"application/octet-stream", "application/x-zip-compressed", "application/x-zip", "application/x-compressed",
          "application/zip", "application/vnd.ms-excel"}


# ─── Der Text ──────────────────────────────────────────────────────────────────────────

def read(raw: bytes, mime: str) -> Optional[str]:
    """►►► **Der Text einer Datei** – oder ``None``, wenn diese Sorte keinen hat oder sie sich nicht öffnen lässt. ◄◄◄"""
    reader = _reader(mime)
    if reader is None:
        return None
    out, size = [], 0
    try:
        for piece in reader(raw):
            out.append(piece)
            size += len(piece)
            if size > MAX_CHARS:
                break
    except Exception:       # noqa: BLE001 – beschädigt oder mit Passwort; was bis dahin gelesen ist, gilt
        if not size:
            return None
    text = _clean("".join(out))
    return (text[:MAX_CHARS] + CUT if len(text) > MAX_CHARS else text) or None


def _clean(text: str) -> str:
    """Zuerst gekürzt, dann geputzt; ohne Zeichen, die keine Datenbank nimmt (NUL, halbe Zeichen)."""
    text = text[:MAX_CHARS + 1].replace("\x00", "").encode("utf-8", "ignore").decode("utf-8")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(row.rstrip() for row in text.split("\n"))).strip()


def _reader(mime: str) -> Optional[Callable[[bytes], Iterator[str]]]:
    if mime.startswith(ODF):
        return _odf
    if mime.startswith("text/") or mime in ("application/json", "application/xml"):
        return _html if mime == "text/html" else _plain
    return {XLSX: _xlsx, DOCX: _docx, PPTX: _pptx, ZIP: _listing, EML: _mail, DXF: _dxf, step.MIME: _step}.get(mime)


def decoded(raw: bytes) -> str:
    """Text in der Schrift, in der er geschrieben ist – ein Export aus Windows ist oft kein UTF-8."""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    if raw[1:400:2].count(0) > len(raw[1:400:2]) * 0.6:       # UTF-16 ohne Kennung: jedes zweite Byte ist leer
        return raw.decode("utf-16-le", "replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def is_text(raw: bytes) -> bool:
    """Sieht der Anfang wie Text aus? Ein Steuerzeichen (ausser Zeilenende und Tabulator) steht nur in anderen Dateien."""
    return bool(raw) and not any(b < 32 and b not in b"\t\n\r\f" for b in raw[:8000])


def _plain(raw: bytes) -> Iterator[str]:
    yield "\n".join(" ".join(row.split()) for row in decoded(raw).splitlines())


def _html(raw: bytes) -> Iterator[str]:
    yield _untagged(decoded(raw))


def _untagged(html: str) -> str:
    """Der Text ohne Auszeichnung – ohne Muster, die an einer kaputten Seite minutenlang suchen."""
    low, kept, at = html.lower(), [], 0
    while m := re.compile(r"<(script|style)\b").search(low, at):
        kept.append(html[at:m.start()])
        end = low.find(f"</{m.group(1)}", m.end())
        at = end if end >= 0 else len(html)
    kept.append(html[at:])
    return " ".join(unescape(re.sub(r"<[^<>]*>", " ", " ".join(kept))).split())


def _step(raw: bytes) -> Iterator[str]:
    yield step.summary(step.parse(raw.decode("utf-8", "replace")))


def _listing(raw: bytes) -> Iterator[str]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = [i.filename for i in z.infolist() if not i.is_dir()]
    yield f"ZIP mit {len(names)} Dateien:\n" + "\n".join(names[:200]) + (CUT if len(names) > 200 else "")


def _mail(raw: bytes) -> Iterator[str]:
    m = message_from_bytes(raw, policy=policy.default)
    for key, word in (("from", "Von"), ("to", "An"), ("cc", "Cc"), ("date", "Datum"), ("subject", "Betreff")):
        if m[key]:
            yield f"{word}: {m[key]}\n"
    files = [n for p in m.iter_attachments() if (n := p.get_filename())]
    if files:
        yield "Anhänge: " + ", ".join(files) + "\n"
    body = m.get_body(preferencelist=("plain", "html"))
    if body is not None:
        try:
            said = body.get_content()
        except LookupError:             # eine Schrift, die es nicht gibt
            said = decoded(body.get_payload(decode=True) or b"")
        yield "\n" + (_untagged(said) if body.get_content_type() == "text/html" else said)


def _mtext(text: str) -> str:
    """Der Text ohne Formatcodes: ``\\P`` neue Zeile, ``\\S`` gestapelt (eine Toleranz), ``\\L`` und Ähnliche ohne Wert."""
    text = re.sub(r"\\S([^;]*);", lambda m: m.group(1).replace("^", "/"), text.replace("\\P", "\n").replace("\\~", " "))
    return re.sub(r"\\[LlOoKk]|\\[fFHCcWQTAp][^;\\]*;|[{}]", "", text)


def _dxf(raw: bytes) -> Iterator[str]:
    """Texte und Masse einer Zeichnung – je Eintrag Paare aus Code und Wert (0 = Art, 1 = Text, 3 = sein Anfang, wenn er
    lang ist, 42 = gemessen)."""
    rows = decoded(raw).splitlines()
    yield "Zeichnung (DXF).\n"
    kind_now, text, measured = "", "", ""
    for code, value in zip(rows[0::2], rows[1::2]):
        code = code.strip()
        value = value if code in ("1", "3") else value.strip()
        if code == "0":
            if kind_now in ("TEXT", "MTEXT", "ATTRIB") and text:
                yield _mtext(text) + "\n"
            elif kind_now == "DIMENSION" and (measured or text):
                yield f"Mass: {text.strip().replace('<>', measured) or measured}\n"
            kind_now, text, measured = value, "", ""
        elif code in ("1", "3"):
            text += value
        elif code == "42" and kind_now == "DIMENSION":
            measured = step.fmt(float(value))


# ─── Office: ein ZIP mit XML ───────────────────────────────────────────────────────────

class _Office(zipfile.ZipFile):
    """Ein ZIP mit einem Vorrat: so viel darf aus der ganzen Datei noch ausgepackt werden."""
    left = MAX_BYTES


def _opened(raw: bytes) -> _Office:
    return _Office(io.BytesIO(raw))


def _tag(e: ET.Element) -> str:
    return e.tag.rpartition("}")[2]


def _attr(e: ET.Element, name: str) -> str:
    return next((v for k, v in e.attrib.items() if k.rpartition("}")[2] == name), "")


def _ends(z: _Office, name: str, drop: tuple[str, ...] = ()) -> Iterator[ET.Element]:
    """Jedes Element, sobald es zu Ende ist."""
    return (e for event, e in _events(z, name, drop) if event == "end")


def _events(z: _Office, name: str, drop: tuple[str, ...] = ()) -> Iterator[tuple[str, ET.Element]]:
    """Anfang und Ende jedes Elements – stückweise, aus dem Vorrat der Datei. ``drop``: gelesen und vergessen – sonst
    wüchse der Speicher mit jeder Zeile."""
    parser, open_ones = ET.XMLPullParser(["start", "end"]), []
    with z.open(name) as f:
        while z.left > 0 and (chunk := f.read(min(65536, z.left))):
            if b"<!DOCTYPE" in chunk or b"<!ENTITY" in chunk:
                raise ValueError("DOCTYPE")
            z.left -= len(chunk)
            parser.feed(chunk)
            for event, e in parser.read_events():
                if event == "end":
                    open_ones.pop()
                yield event, e
                if event == "start":
                    open_ones.append(e)
                elif open_ones and _tag(e) in drop:
                    open_ones[-1].remove(e)


def _numbered(z: _Office, pattern: str) -> list[str]:
    """Die Teile eines Musters in ihrer Reihenfolge – Blatt 2 vor Blatt 10."""
    found = [(int(m.group(1) or 0), n) for n in z.namelist() if (m := re.fullmatch(pattern, n))]
    return [n for _, n in sorted(found)][:MAX_PARTS]


def _paragraphs(z: _Office, name: str) -> Iterator[str]:
    """Word und PowerPoint: ``t`` ist Text, ``p`` ein Absatz, ``tc`` eine Zelle, ``tr`` eine Zeile."""
    line, cells = "", []
    for event, e in _events(z, name, ("p", "tr")):
        tag = _tag(e)
        if event == "start":
            if tag == "tbl":            # was davor stand, gehört nicht in die erste Zelle
                yield line
                line = ""
        elif tag == "t":
            line += e.text or ""
        elif tag in ("tab", "br", "cr"):
            line += " "
        elif tag == "p":
            line += "\n"
        elif tag == "tc":
            cells.append(" ".join(line.split()))
            line = ""
        elif tag == "tr":
            yield " | ".join(cells) + "\n"
            cells = []
    yield line


def _docx(raw: bytes) -> Iterator[str]:
    with _opened(raw) as z:
        for name in (*_numbered(z, r"word/header(\d*)\.xml"), "word/document.xml",
                     *_numbered(z, r"word/footer(\d*)\.xml")):
            yield from _paragraphs(z, name)
            yield "\n"


def _pptx(raw: bytes) -> Iterator[str]:
    with _opened(raw) as z:
        for i, name in enumerate(_numbered(z, r"ppt/slides/slide(\d+)\.xml"), 1):
            yield f"[Folie {i}]\n"
            yield from _paragraphs(z, name)
            yield "\n"


def _odf(raw: bytes) -> Iterator[str]:
    """LibreOffice (Text, Tabelle, Folien): ``p`` und ``h`` sind Absätze, ``table-cell`` eine Zelle."""
    line, cells, inside = "", [], 0
    with _opened(raw) as z:
        for event, e in _events(z, "content.xml", ("table-row",)):
            tag = _tag(e)
            if event == "start":
                inside += tag in ("p", "h")
                if tag == "table":
                    yield line
                    line = ""
            elif tag in ("p", "h"):
                inside -= 1
                if not inside:          # ein Absatz im Absatz (Fussnote) steht im äusseren
                    line += _said(e) + "\n"
                    e.clear()
            elif tag in ("table-cell", "covered-table-cell"):
                times = min(int(_attr(e, "number-columns-repeated") or 1), MAX_COLS)
                cells += [" ".join(line.split())] * times
                line = ""
            elif tag == "table-row":
                yield _row(cells)
                cells = []
    yield line


def _said(e: ET.Element) -> str:
    """Der Text eines Absatzes – Tabulator, Umbruch und Leerzeichen sind darin eigene Elemente."""
    out, todo = [], [e]
    while todo:
        x = todo.pop()
        if isinstance(x, str):
            out.append(x)
            continue
        out.append({"tab": " ", "s": " ", "line-break": "\n"}.get(_tag(x), "") + (x.text or ""))
        for child in reversed(x):
            todo += [child.tail or "", child]
    return "".join(out)


def _row(cells: list[str]) -> str:
    """Eine Zeile – leere Zellen behalten ihren Platz (sonst stünde das Haben im Soll), nur am Ende fallen sie weg."""
    while cells and not cells[-1]:
        cells.pop()
    return " | ".join(cells) + "\n" if cells else ""


def _shared(z: _Office) -> list[str]:
    """Die Texte einer Excel-Mappe – die Zellen nennen nur ihre Nummer."""
    out, size = [], 0
    if "xl/sharedStrings.xml" in z.namelist():
        for e in _ends(z, "xl/sharedStrings.xml", ("si",)):
            if _tag(e) == "si":
                out.append("".join(t.text or "" for t in e.iter() if _tag(t) == "t"))
                size += len(out[-1])
                if size > 20 * MAX_CHARS:
                    break
    return out


def _date_styles(z: _Office) -> set[int]:
    """Welche Zellformate ein Datum zeigen – Excel speichert es als Zahl der Tage."""
    if "xl/styles.xml" not in z.namelist():
        return set()
    custom: set[int] = set()
    for e in _ends(z, "xl/styles.xml"):
        if _tag(e) == "numFmt":
            bare = re.sub(r"\"[^\"]*\"|\[[^\]]*\]|\\.", "", _attr(e, "formatCode")).lower()
            if re.search(r"[dy]", bare):
                custom.add(int(_attr(e, "numFmtId")))
        elif _tag(e) == "cellXfs":
            ids = [int(_attr(x, "numFmtId") or 0) for x in e]
            return {i for i, n in enumerate(ids) if n in custom or 14 <= n <= 17 or n == 22}
    return set()


def _sheets(z: _Office) -> list[tuple[str, str]]:
    """Name und Teil jedes Blatts, in der Reihenfolge der Mappe."""
    where = {_attr(e, "Id"): _attr(e, "Target") for e in _ends(z, "xl/_rels/workbook.xml.rels")
             if _tag(e) == "Relationship"}
    out = []
    for e in _ends(z, "xl/workbook.xml"):
        target = where.get(_attr(e, "id"), "") if _tag(e) == "sheet" else ""
        part = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
        if target and part in z.namelist() and part not in [p for _, p in out]:
            out.append((_attr(e, "name"), part))
    return out[:MAX_PARTS]


def _xlsx(raw: bytes) -> Iterator[str]:
    with _opened(raw) as z:
        shared, dates = _shared(z), _date_styles(z)
        epoch = datetime(1904, 1, 1) if any(
            _tag(e) == "workbookPr" and _attr(e, "date1904") in ("1", "true")
            for e in _ends(z, "xl/workbook.xml")) else datetime(1899, 12, 30)
        for name, part in _sheets(z):
            yield f"[Blatt «{name}»]\n"
            for e in _ends(z, part, ("row",)):
                if _tag(e) != "row":
                    continue
                cells: list[str] = []
                for c in (c for c in e if _tag(c) == "c"):
                    cells += [""] * (min(_column(_attr(c, "r")), MAX_COLS) - len(cells))
                    cells.append(_cell(c, shared, dates, epoch))
                yield _row(cells)
            yield "\n"


def _column(ref: str) -> int:
    """Die Spalte einer Zelle, ab 0: «C7» → 2. Leere Zellen stehen nicht in der Datei."""
    n = 0
    for ch in ref.rstrip("0123456789")[:3]:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _cell(c: ET.Element, shared: list[str], dates: set[int], epoch: datetime) -> str:
    sort = _attr(c, "t")
    if sort == "inlineStr":
        return " ".join("".join(t.text or "" for t in c.iter() if _tag(t) == "t").split())
    value = next((v.text or "" for v in c if _tag(v) == "v"), "")
    if sort == "s":
        i = int(value) if value.isdigit() else -1
        return " ".join(shared[i].split()) if 0 <= i < len(shared) else ""
    if sort == "b":
        return "Ja" if value == "1" else "Nein"
    if value and not sort.strip("n") and int(_attr(c, "s") or 0) in dates:
        try:
            at = epoch + timedelta(days=float(value))
        except (ValueError, OverflowError):
            return value
        return f"{at:%d.%m.%Y}" + (f" {at:%H:%M}" if float(value) % 1 else "")
    if value and not sort.strip("n"):
        try:                                       # 0.1 + 0.2 steht als 0.30000000000000004 in der Datei
            return f"{float(value):.12g}" if "." in value or "E" in value else value
        except ValueError:
            return value
    return " ".join(value.split())
