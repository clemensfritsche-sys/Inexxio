"""**Der Korb** – jede Datei, abgelegt in **Cloud Storage**, ausgeliefert per Token.

Zwei Wege hinein: ``store_raw`` legt die Datei eines Dokuments unverändert ab (die eine
Ablage, ``services/documents``); ``store_image`` normalisiert ein Bild, das kein Dokument
ist (die Unterschrift, die Fotos einer Anfrage).

**Wo die Bytes liegen, weiss nur dieser Dienst** (``keep`` · ``bytes_of`` · ``discard``):
im Bucket der Umgebung (``FILES_BUCKET``, Objektname = Token, privat) – die Zeile hält dann
nur Name, Sorte, Grösse. Ohne Bucket (lokal, Tests) oder wenn er gerade nicht schreibbar ist,
bleiben sie in der Zeile (``data``) – eine Datei geht nie verloren, weil der Speicher hakt.
Gelesen wird beides gleich. Die Verbraucher kennen nur die URL ``/api/v1/attachments/{token}``.

**Die Datei eines vertraulichen Dokuments** (Schloss oder privater Teil, ``access.closed``) hat keine feste
Adresse: ``sealed_url`` gibt sie signiert und befristet aus – nach der Leseprüfung, ``documents.file_urls`` –,
und ``assert_seal`` prüft sie bei jedem Abruf.
"""

import hashlib
import hmac
import io
import secrets
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from ..core import outside, signed
from ..core.config import get_settings
from ..domain import file_text
from ..models import Attachment
from ..domain.errors import Gone, Invalid, NotFound, Rejected, TooLarge, Unavailable
from ..core import report

_MAX_EDGE = 1600          # längste Kante in px (für eine Foto-Doku reicht das dicke)
_JPEG_QUALITY = 82
_MAX_UPLOAD_BYTES = 20 * 1024 * 1024   # 20 MB Rohupload-Limit (vor Verkleinerung)
_MAX_PIXELS = 40_000_000   # ~40 MP – Schutz vor Decompression-Bombs (kleine Datei, riesige Fläche)


def flat(img):
    """Ein Bild nach RGB bringen und dabei etwaige **Transparenz auf WEISS** legen.

    Für gezeichnete Unterschriften (transparentes PNG): ein direktes ``convert("RGB")``
    machte die Fläche schwarz."""
    from PIL import Image
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        bg.alpha_composite(rgba)
        return bg.convert("RGB")
    if img.mode.startswith("I;16"):       # 16 Bit Grau: ``convert`` schnitte ab statt zu teilen – die Seite wäre weiss
        img = img.convert("I").point(lambda v: v * (1 / 256)).convert("L")
    return img.convert("RGB")


_ONE = threading.Lock()
#: So lange wartet ein Bild, bis das vorige fertig ist (Sekunden).
_WAIT = 40


@contextmanager
def one_picture():
    """►► **Nur ein Bild zugleich** – ein Foto braucht entpackt hunderte MB. ◄◄"""
    if not _ONE.acquire(timeout=_WAIT):
        raise Unavailable("Es werden gerade viele Bilder verarbeitet – bitte gleich noch einmal.")
    try:
        yield
    finally:
        _ONE.release()


def open_picture(raw: bytes):
    """Ein Bild öffnen – höchstens ``_MAX_PIXELS`` Punkte, geprüft vor dem Entpacken."""
    from PIL import Image
    img = Image.open(io.BytesIO(raw))
    if img.width * img.height > _MAX_PIXELS:
        raise TooLarge("Bildauflösung zu hoch")
    return img


def _shrink(img):
    """**Zuerst verkleinern, dann drehen und Transparenz auflösen** – so liegt das Bild nie mehrmals in voller Grösse im
    Speicher. Pillow rechnet Transparenz beim Verkleinern mit ein, die Ränder einer Unterschrift bleiben sauber; nur
    eine Farbtabelle muss vorher aufgelöst sein (sie liesse sich bloss grob verkleinern)."""
    from PIL import ImageOps
    if img.mode not in ("RGB", "RGBA", "L", "LA", "CMYK", "YCbCr"):
        img = img.convert("RGBA" if "transparency" in img.info else "RGB")
    img.thumbnail((_MAX_EDGE, _MAX_EDGE))
    return flat(ImageOps.exif_transpose(img))     # Handy-Fotos korrekt drehen, Transparenz auf WEISS


def as_jpeg(raw: bytes, width: int) -> bytes:
    """Ein Bild verkleinert als JPEG – für die öffentliche Website (``sales.picture``); nie grösser als das Original."""
    from PIL import ImageOps
    try:
        with one_picture():
            img = open_picture(raw)
            if img.mode not in ("RGB", "RGBA", "L", "LA", "CMYK", "YCbCr"):
                img = img.convert("RGBA" if "transparency" in img.info else "RGB")
            img.thumbnail((width, width * 2))
            out = io.BytesIO()
            flat(ImageOps.exif_transpose(img)).save(out, format="JPEG", quality=_JPEG_QUALITY, optimize=True, progressive=True)
            return out.getvalue()
    except Rejected:
        raise
    except Exception as exc:                                   # noqa: BLE001 – ein kaputtes Bild ist kein 500
        raise Invalid("Das Bild lässt sich nicht lesen.") from exc


def store_image(db: Session, raw: bytes, filename: str | None) -> Attachment:
    """Rohes Bild normalisieren (EXIF/Grösse/JPEG) und als ``Attachment`` ablegen (flush,
    kein commit – der Aufrufer schliesst ab). Wirft 400 bei ungültigem Bild, 413 zu gross.

    Die GESAMTE Pillow-Verarbeitung liegt im Try (inkl. thumbnail/save), damit ein bösartiges
    Bild nie einen 500/Worker-Crash auslöst, sondern sauber als 400 abgewiesen wird. Zusätzlich
    ein hartes Pixel-Limit gegen Decompression-Bombs (kleine Datei ⇒ Gigapixel-Fläche)."""
    if not raw:
        raise Invalid("Leere Datei")
    if len(raw) > _MAX_UPLOAD_BYTES:
        raise TooLarge("Datei zu gross (max. 20 MB)")
    try:
        with one_picture():
            buf = io.BytesIO()
            _shrink(open_picture(raw)).save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
        data = buf.getvalue()
    except Rejected:
        raise
    except Exception:
        raise Invalid("Ungültiges oder nicht unterstütztes Bild")
    att = Attachment(
        token=secrets.token_urlsafe(24),
        mime="image/jpeg",
        filename=(filename or None),
        byte_size=len(data),
    )
    keep(att, data)
    db.add(att)
    db.flush()
    return att


#: **Ein Dokument darf jede Datei sein** – bis zu dieser Grösse. Cloud Run nimmt höchstens
#: 32 MB je Anfrage an; darunter bleibt Luft für den Rest des Formulars. **Eine Grenze für
#: jeden Weg hinein** – Lesen, Freigeben und das «+» prüfen dieselbe (``assert_size``).
MAX_FILE_BYTES = 30 * 1024 * 1024


def size_problem(raw: bytes) -> str | None:
    """Warum diese Datei nicht angenommen wird – oder ``None``."""
    if not raw:
        return "Leere Datei"
    if len(raw) > MAX_FILE_BYTES:
        mb = len(raw) / 1024 / 1024
        video = (file_text.kind(raw) or "").startswith("video/")
        return (f"Die Datei ist {mb:.1f} MB gross – höchstens {MAX_FILE_BYTES // 1024 // 1024} MB. "
                + ("Ein Video wird kleiner, wenn es kürzer oder in 720p ist." if video
                   else "Mit «Dokument scannen» im ERP oder als komprimiertes PDF wird sie kleiner."))
    return None


def assert_size(raw: bytes) -> None:
    """Dieselbe Regel als Tor (``size_problem``)."""
    why = size_problem(raw)
    if why:
        raise (Invalid if not raw else TooLarge)(why, field="files")


def store_raw(db: Session, raw: bytes, filename: str | None, mime: str) -> Attachment:
    """**Eine Datei unverändert in den Korb** – für Dokumente (PDF, Bild, Tabelle, Video …).
    Ein Dokument ist das Original; verkleinert wird nichts. Die Sorte steht am Inhalt (``file_text.sniff``)."""
    assert_size(raw)
    att = Attachment(token=secrets.token_urlsafe(24), mime=file_text.sniff(raw, mime),
                     filename=(filename or None), byte_size=len(raw))
    keep(att, raw)
    db.add(att)
    db.flush()
    return att


def get_by_token(db: Session, token: str) -> Attachment:
    att = db.query(Attachment).filter(
        Attachment.token == token).first()
    if not att:
        raise NotFound("Bild nicht gefunden")
    return att


def public_url(att: Attachment) -> str:
    """Relative URL (Token) – die Verbraucher speichern diesen String."""
    return public_url_of(att.token)


def public_url_of(token: str) -> str:
    return f"/api/v1/attachments/{token}"


def numbered(url: str, number: int) -> str:
    """Dieselbe Adresse, im Namen eines Dokuments (``routers/attachments``: ``nr``) – für den Dateinamen."""
    return f"{url}{'&' if '?' in url else '?'}nr={number}"


def _name_mark(token: str) -> str:
    return signed.fingerprint(f"name:{token}")[:16]


def named(url: str, token: str) -> str:
    """Dieselbe Adresse mit der Marke, dass die Datei draussen nach dem Dokument heisst (``routers/attachments``: ``n``).
    Der Name selbst steht nicht darin: Adressen landen im Verlauf des Browsers und in Protokollen."""
    return f"{url}{'&' if '?' in url else '?'}n={_name_mark(token)}"


def may_name(mark: str, token: str) -> bool:
    """Haben wir diese Marke ausgegeben? Wer nur den Schlüssel hat, erfährt den Namen des Dokuments nicht."""
    return hmac.compare_digest(mark.encode(), _name_mark(token).encode())


#: ►► **Die Adresse einer vertraulichen Datei** gilt zwei Abschnitte weit: 8 bis 16 Stunden – ein Arbeitstag mit
#: offener Seite. ◄◄ Das Ende liegt auf einem festen Raster: innerhalb eines Abschnitts ist die Adresse dieselbe,
#: ein neu gelesener Datensatz lädt das Papier nicht neu.
SEAL_STEP = 8 * 60 * 60
_SEAL = "file"


def _lock_mark(viewers: Optional[Iterable[int]]) -> str:
    """Das Schloss als kurze Prüfsumme: ändert es sich, gilt keine frühere Adresse mehr."""
    return hashlib.sha256(repr(None if viewers is None else sorted(viewers)).encode()).hexdigest()[:12]


def sealed_url(att_id: int, token: str, viewers: Optional[Iterable[int]]) -> str:
    """Die befristete Adresse einer vertraulichen Datei – nur für den, der das Dokument eben sehen durfte."""
    now = int(time.time())
    ttl = (now // SEAL_STEP + 2) * SEAL_STEP - now
    return f"{public_url_of(token)}?s={signed.sign({'f': att_id, 'v': _lock_mark(viewers)}, _SEAL, ttl)}"


def assert_seal(seal: str, att: Attachment, viewers: Optional[Iterable[int]]) -> None:
    """Gehört ``seal`` zu dieser Datei, zu ihrem heutigen Schloss, und ist es noch gültig? Sonst 410."""
    try:
        if signed.read(seal, _SEAL) == {"f": att.id, "v": _lock_mark(viewers)}:
            return
    except signed.BadLink:
        pass
    raise Gone("Diese Adresse gilt nicht mehr. Bitte das Dokument neu öffnen.")


#: Was der Browser direkt zeigen darf. Alles andere (SVG, XML, Office …) wird heruntergeladen (``attachment``).
#: Eingebettet (Bild, Video, 3D-Modell) lädt die Oberfläche es trotzdem.
INLINE_SAFE = ("image/jpeg", "image/png", "image/webp", "image/gif", "application/pdf")
#: ►► **Ein Papier in HTML öffnet sich, aber nie mit Skripten.** ◄◄ So liegen die Papiere des ERP ab (Rechnung,
#: Lohnabrechnung) und die AGB auf der Website; heruntergeladen wären sie für die Kundschaft weg. Die Sperre
#: setzt am Dienst die Sandbox; über unsere Adresse ersetzt Firebase Hosting sie durch die eigene Regel für
#: ``/api/v1/attachments/**`` (``firebase.json``, ohne ``script-src``; Wächter ``frontend/scripts/hosting.test.mjs``).
PAPER = "text/html"


#: ►►► **Eine Datei ist privat** – wer den Link hat, sieht sie; ein geteilter Zwischenspeicher
#: (das CDN von Firebase Hosting, ein Proxy) behält sie nie. ``public`` nur, was ohnehin
#: öffentlich ist (die Rechtstexte der Website, ``documents.is_public_file``).
PRIVATE_CACHE = "private, max-age=86400"
PUBLIC_CACHE = "public, max-age=31536000, immutable"
#: Vertraulich: auch der eigene Browser behält sie nicht.
CLOSED_CACHE = "private, no-store"


def serve_headers(att: Attachment, *, public: bool = False, closed: bool = False,
                  filename: str | None = None) -> dict[str, str]:
    """``filename``: der Name beim Herunterladen, sonst der, mit dem die Datei kam."""
    filename = filename or att.filename
    headers = {"Cache-Control": CLOSED_CACHE if closed else PUBLIC_CACHE if public else PRIVATE_CACHE,
               "X-Content-Type-Options": "nosniff"}
    shown = att.mime in INLINE_SAFE or att.mime == PAPER
    if att.mime not in INLINE_SAFE:
        headers["Content-Security-Policy"] = "sandbox"
    if filename or not shown:
        from urllib.parse import quote
        name = f"; filename*=UTF-8''{quote(filename)}" if filename else ""
        headers["Content-Disposition"] = ("inline" if shown else "attachment") + name
    return headers


# ---------------------------------------------------------------------------
# Wo die Bytes liegen – Cloud Storage, sonst die Zeile
# ---------------------------------------------------------------------------

#: So lange darf der Speicher schweigen (Sekunden, samt Wiederholung). Danach greift der Ausweg: beim Ablegen bleibt
#: die Datei in der Zeile, beim Lesen sagt es ein Satz. Eine Handlung hält dabei Sperren (Rechnung stellen).
_PATIENCE = 10


def _patience() -> dict:
    from google.cloud.storage.retry import DEFAULT_RETRY
    return {"timeout": _PATIENCE, "retry": DEFAULT_RETRY.with_timeout(_PATIENCE)}


_client = None
#: In einem Lauf, der zurückgerollt wird (Vorschau eines Belegs, Probelauf eines Handgriffs),
#: geht nichts in den Bucket – sonst bliebe dort eine Datei ohne Zeile liegen.
_IN_DATABASE: ContextVar[bool] = ContextVar("attachments_in_database", default=False)


def bucket():
    """Der Bucket dieser Umgebung – oder ``None`` (keiner gesetzt)."""
    name = get_settings().files_bucket
    if not name:
        return None
    global _client
    if _client is None:
        from google.cloud import storage
        _client = storage.Client()
    return _client.bucket(name)


@contextmanager
def in_database():
    """Was hier entsteht, bleibt in der Zeile – für einen Lauf, der zurückgerollt wird."""
    token = _IN_DATABASE.set(True)
    try:
        yield
    finally:
        _IN_DATABASE.reset(token)


def _here() -> bool:
    """Bleiben die Bytes in der Zeile? – in jedem Lauf, der zurückgerollt wird."""
    return _IN_DATABASE.get() or outside.probing()


def keep(att: Attachment, raw: bytes) -> None:
    """**Die Bytes ablegen** – im Bucket, sonst in der Zeile. Ein Fehler des Speichers kostet
    nie die Datei: sie bleibt dann in der Datenbank, und das Log sagt es."""
    target = None if _here() else bucket()
    if target is not None:
        try:
            target.blob(att.token).upload_from_string(raw, content_type=att.mime, **_patience())
            att.data = None
            return
        except Exception as exc:                                   # noqa: BLE001
            report.warn(f"Cloud Storage nicht schreibbar ({exc!r}) – Datei bleibt in der DB.")
    att.data = raw


def bytes_of(att: Attachment) -> bytes:
    """**Die Bytes einer Datei** – aus der Zeile oder aus dem Bucket."""
    if att.data is not None:
        return bytes(att.data)
    target = bucket()
    if target is None:
        raise Unavailable("Die Datei liegt im Speicher, der hier nicht eingerichtet ist.")
    try:
        return target.blob(att.token).download_as_bytes(**_patience())
    except Exception as exc:                                       # noqa: BLE001
        if type(exc).__name__ == "NotFound":
            raise NotFound("Diese Datei gibt es nicht mehr.")
        report.warn(f"Cloud Storage nicht lesbar ({exc!r})")
        raise Unavailable("Die Datei ist gerade nicht erreichbar – bitte gleich noch einmal.")


def discard(db: Session, att: Attachment) -> None:
    """**Eine Datei löschen** – die Zeile, und erst nach dem Commit das Objekt im Bucket (rollt
    die Transaktion zurück, ist die Datei noch da)."""
    if att.data is None and bucket() is not None:
        name = att.token

        def _drop() -> None:
            try:
                bucket().blob(name).delete(**_patience())
            except Exception as exc:                               # noqa: BLE001
                report.warn(f"Objekt {name} nicht gelöscht ({exc!r})")
        outside.after(db, _drop)
    db.delete(att)
