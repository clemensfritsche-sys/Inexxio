"""►►► **Was in einer Datei steht – als Text, ohne KI und ohne Bibliothek.** ◄◄◄

Die KI liest PDF, Bilder und Text selbst. Alles andere bekommt sie als Text von hier: Excel, Word, PowerPoint und
LibreOffice (ein ZIP mit XML), E-Mails (``.eml``), Zeichnungen (DXF: Texte und Masse), 3D-Modelle (``step.summary``) und bei einem ZIP
die Liste der Dateien. Was hier keinen Text ergibt (``None``), tippt der Mensch.

**Eine fremde Datei darf den Dienst nie lahmlegen**: gelesen wird stückweise, höchstens ``MAX_BYTES`` je Teil und
``MAX_CHARS`` im Ganzen; ein XML mit eigenen Definitionen (DOCTYPE) wird nicht gelesen – Office schreibt nie eines."""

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

MAX_CHARS = 60_000
#: So viel eines Teils wird höchstens ausgepackt – ein kleines ZIP kann Gigabytes enthalten.
MAX_BYTES = 20 * 1024 * 1024
MAX_PARTS = 60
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
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, ValueError):
        pass
    return ZIP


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
    except (zipfile.BadZipFile, ET.ParseError, OSError, RuntimeError, NotImplementedError, ValueError, KeyError,
            IndexError, LookupError, EOFError):
        if not size:
            return None             # beschädigt oder mit Passwort – was bis dahin gelesen ist, gilt
    text = re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", "".join(out))).strip()
    return (text[:MAX_CHARS] + CUT if len(text) > MAX_CHARS else text) or None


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
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def _plain(raw: bytes) -> Iterator[str]:
    yield "\n".join(" ".join(row.split()) for row in decoded(raw).splitlines())


def _html(raw: bytes) -> Iterator[str]:
    yield _untagged(decoded(raw))


def _untagged(html: str) -> str:
    bare = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", bare)).split())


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
        said = body.get_content()
        yield "\n" + (_untagged(said) if body.get_content_type() == "text/html" else said)


def _dxf(raw: bytes) -> Iterator[str]:
    """Texte und Masse einer Zeichnung – je Eintrag Paare aus Code und Wert (0 = Art, 1 = Text, 42 = gemessen)."""
    rows = decoded(raw).splitlines()
    yield "Zeichnung (DXF).\n"
    kind_now, text, measured = "", "", ""
    for code, value in zip(rows[0::2], rows[1::2]):
        code, value = code.strip(), value.strip()
        if code == "0":
            if kind_now in ("TEXT", "MTEXT", "ATTRIB") and text:
                yield re.sub(r"\\[A-Za-z][^;\\]*;|[{}]", "", text.replace("\\P", "\n")) + "\n"
            elif kind_now == "DIMENSION" and (measured or text):
                yield f"Mass: {text.replace('<>', measured) or measured}\n"
            kind_now, text, measured = value, "", ""
        elif code == "1":
            text = value
        elif code == "42" and kind_now == "DIMENSION":
            measured = step.fmt(float(value))


# ─── Office: ein ZIP mit XML ───────────────────────────────────────────────────────────

def _tag(e: ET.Element) -> str:
    return e.tag.rpartition("}")[2]


def _attr(e: ET.Element, name: str) -> str:
    return next((v for k, v in e.attrib.items() if k.rpartition("}")[2] == name), "")


def _ends(z: zipfile.ZipFile, name: str) -> Iterator[ET.Element]:
    """Jedes Element, sobald es zu Ende ist."""
    return (e for event, e in _events(z, name) if event == "end")


def _events(z: zipfile.ZipFile, name: str) -> Iterator[tuple[str, ET.Element]]:
    """Anfang und Ende jedes Elements – stückweise gelesen, höchstens ``MAX_BYTES``."""
    parser, left = ET.XMLPullParser(["start", "end"]), MAX_BYTES
    with z.open(name) as f:
        while left > 0 and (chunk := f.read(min(65536, left))):
            if b"<!DOCTYPE" in chunk or b"<!ENTITY" in chunk:
                raise ValueError("DOCTYPE")
            left -= len(chunk)
            parser.feed(chunk)
            yield from parser.read_events()


def _numbered(z: zipfile.ZipFile, pattern: str) -> list[str]:
    """Die Teile eines Musters in ihrer Reihenfolge – Blatt 2 vor Blatt 10."""
    found = [(int(m.group(1) or 0), n) for n in z.namelist() if (m := re.fullmatch(pattern, n))]
    return [n for _, n in sorted(found)][:MAX_PARTS]


def _paragraphs(z: zipfile.ZipFile, name: str) -> Iterator[str]:
    """Word und PowerPoint: ``t`` ist Text, ``p`` ein Absatz, ``tc`` eine Zelle, ``tr`` eine Zeile."""
    line, cells = "", []
    for event, e in _events(z, name):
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
            e.clear()
        elif tag == "tc":
            cells.append(" ".join(line.split()))
            line = ""
        elif tag == "tr":
            yield " | ".join(cells) + "\n"
            cells = []
            e.clear()
    yield line


def _docx(raw: bytes) -> Iterator[str]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for name in (*_numbered(z, r"word/header(\d*)\.xml"), "word/document.xml",
                     *_numbered(z, r"word/footer(\d*)\.xml")):
            yield from _paragraphs(z, name)
            yield "\n"


def _pptx(raw: bytes) -> Iterator[str]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for i, name in enumerate(_numbered(z, r"ppt/slides/slide(\d+)\.xml"), 1):
            yield f"[Folie {i}]\n"
            yield from _paragraphs(z, name)
            yield "\n"


def _odf(raw: bytes) -> Iterator[str]:
    """LibreOffice (Text, Tabelle, Folien): ``p`` und ``h`` sind Absätze, ``table-cell`` eine Zelle."""
    line, cells = "", []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for event, e in _events(z, "content.xml"):
            tag = _tag(e)
            if event == "start":
                if tag == "table":
                    yield line
                    line = ""
            elif tag in ("p", "h"):
                line += "".join(e.itertext()) + "\n"
            elif tag == "table-cell":
                cells.append(" ".join(line.split()))
                line = ""
            elif tag == "table-row":
                if any(cells):
                    yield " | ".join(c for c in cells if c) + "\n"
                cells = []
                e.clear()
    yield line


def _shared(z: zipfile.ZipFile) -> list[str]:
    """Die Texte einer Excel-Mappe – die Zellen nennen nur ihre Nummer."""
    out, size = [], 0
    if "xl/sharedStrings.xml" in z.namelist():
        for e in _ends(z, "xl/sharedStrings.xml"):
            if _tag(e) == "si":
                out.append("".join(t.text or "" for t in e.iter() if _tag(t) == "t"))
                size += len(out[-1])
                e.clear()
                if size > 20 * MAX_CHARS:
                    break
    return out


def _date_styles(z: zipfile.ZipFile) -> set[int]:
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


def _sheets(z: zipfile.ZipFile) -> list[tuple[str, str]]:
    """Name und Teil jedes Blatts, in der Reihenfolge der Mappe."""
    where = {_attr(e, "Id"): _attr(e, "Target") for e in _ends(z, "xl/_rels/workbook.xml.rels")
             if _tag(e) == "Relationship"}
    out = []
    for e in _ends(z, "xl/workbook.xml"):
        target = where.get(_attr(e, "id"), "") if _tag(e) == "sheet" else ""
        part = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
        if target and part in z.namelist():
            out.append((_attr(e, "name"), part))
    return out[:MAX_PARTS]


def _xlsx(raw: bytes) -> Iterator[str]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        shared, dates = _shared(z), _date_styles(z)
        epoch = datetime(1904, 1, 1) if any(
            _tag(e) == "workbookPr" and _attr(e, "date1904") in ("1", "true")
            for e in _ends(z, "xl/workbook.xml")) else datetime(1899, 12, 30)
        for name, part in _sheets(z):
            yield f"[Blatt «{name}»]\n"
            for e in _ends(z, part):
                if _tag(e) != "row":
                    continue
                cells = [_cell(c, shared, dates, epoch) for c in e if _tag(c) == "c"]
                e.clear()
                if any(cells):
                    yield " | ".join(c for c in cells if c) + "\n"
            yield "\n"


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
