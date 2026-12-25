"""►►► **Das Foto in der Unterschrift – eine eigene Kopie, in der Schräge des Hauses.** ◄◄◄ (U98)

**Das Bild gehört zur Adresse, nicht zum Namen**: eine Mail aus dem persönlichen Postfach (``u<Nummer>``) trägt das Foto
der Person, jede andere das Zeichen von INEXXIO (``mail_layout.SIGNET``); ohne Foto auch sie das Zeichen.

* **Nie beim Senden bei Google holen**: der Takt (``refresh``) legt die Kopie an, das Senden liest sie nur (``address``).
  Bis sie da ist, steht das Zeichen.
* **Ein neues Foto ist eine neue Adresse** (der Name trägt eine Prüfsumme der Quelle) – alte Mails behalten ihr Bild.
* **Wer nicht mehr zum Personal gehört, dessen Fotos löscht der Takt**; ihre Adresse zeigt danach das Zeichen
  (``routers/communication.portrait_image``).
* **Ohne eigenes Foto liefert Google eine farbige Kachel mit einem Buchstaben** – die ist kein Foto (``_is_tile``).
"""

from __future__ import annotations

import io
import re
from typing import Optional
from urllib.parse import urlsplit

import httpx
from sqlalchemy.orm import Session

from ..core import clock, signed
from ..core.config import get_settings
from ..domain import policy
from ..models import Attachment, Mailbox, UserProfile
from . import attachments, log, tick

PATH = "/api/v1/mail/portrait/"
#: In der Mail 50 px wie das Zeichen (``mail_layout.SIGNET_SIZE``), dreifach gerechnet; Schräge und Ecken wie dort
#: (``website/scripts/make-assets.mjs`` ``signetPoints``), in Teilen der Kante.
EDGE = 150
_SLANT, _CORNER = 13.3 / 50, 3 / 50
_HOST = "googleusercontent.com"
_MAX_BYTES = 5_000_000
_NAME = re.compile(r"p[0-9a-f]{16}-[0-9a-f]{32}")
#: Im Log: hinter dieser Adresse steht kein Foto – sie wird nicht noch einmal geholt.
NONE = "portrait.none"


def _prefix(object_id: int) -> str:
    return f"p{signed.fingerprint(f'portrait:{object_id}')[:16]}-"


def _name(person: UserProfile) -> str:
    return _prefix(person.object_id) + signed.fingerprint(f"portrait:{person.photo_url}")


def _find(db: Session, name: str) -> Optional[Attachment]:
    return db.query(Attachment).filter(Attachment.token == name).first() if _NAME.fullmatch(name) else None


def address(db: Session, person: UserProfile) -> str:
    """Die Adresse des Fotos für ``<img src>`` – leer, solange es keine Kopie gibt."""
    if not person.photo_url or _find(db, _name(person)) is None:
        return ""
    return f"{get_settings().frontend_base_url.rstrip('/')}{PATH}{_name(person)}.png"


def picture(db: Session, name: str) -> Optional[bytes]:
    """Das Bild hinter einer Adresse – ``None``: es gibt es nicht (mehr)."""
    att = _find(db, name)
    return attachments.bytes_of(att) if att is not None else None


# ---------------------------------------------------------------------------
# Im Takt: holen und aufräumen
# ---------------------------------------------------------------------------

def refresh(db: Session, deadline: float) -> dict[str, int]:
    """Fehlende Kopien holen (wer ein persönliches Postfach verbunden hat), die von Ausgetretenen löschen."""
    everyone = _with_mailbox(db)
    gone = sum(_forget(db, p) for p, _ in everyone if not policy.is_staff(p))
    db.commit()
    todo = [p.object_id for p, active in everyone if active and policy.is_staff(p) and _missing(db, p)]
    ran = tick.each(db, todo, _fetch_one, deadline, what="portrait", failed=_failed)
    return {"fetched": sum(ran.done), "forgotten": gone, "failed": ran.failed}


def _with_mailbox(db: Session) -> list[tuple[UserProfile, bool]]:
    """Wer je ein persönliches Postfach verbunden hat, und ob es noch verbunden ist."""
    from ..domain import communication as dc
    boxes: dict[int, bool] = {}
    for channel, active in db.query(Mailbox.channel, Mailbox.is_active):
        nr = dc.person_of(channel)
        if nr is not None:
            boxes[nr] = boxes.get(nr, False) or active
    found = db.query(UserProfile).filter(UserProfile.object_id.in_(boxes)).all() if boxes else []
    return [(p, boxes[p.object_id]) for p in found]


def _missing(db: Session, person: UserProfile) -> bool:
    if not person.photo_url or not _ours(person.photo_url):
        return False
    name = _name(person)
    return (_find(db, name) is None and not log.tries(db, NONE, "item", name)
            and not tick.gave_up(db, "portrait", _try(name)))


def _try(name: str) -> str:
    """Gezählt je Monat: ein Ausfall bei Google kostet das Foto nicht für immer."""
    return f"{name}:{clock.today():%Y-%m}"


def _failed(db: Session, object_id: int, problem: str) -> None:
    person = db.query(UserProfile).filter(UserProfile.object_id == object_id).one()
    tick.item_failed("portrait")(db, _try(_name(person)), problem)


def _fetch_one(db: Session, object_id: int) -> bool:
    person = db.query(UserProfile).filter(UserProfile.object_id == object_id).one()
    cut = slanted(_fetch(person.photo_url))
    if cut is None:
        log.event(db, NONE, person.object_id, {"item": _name(person)})
        return False
    att = Attachment(token=_name(person), mime="image/png", byte_size=len(cut))
    attachments.keep(att, cut)
    db.add(att)
    db.flush()
    return True


def _forget(db: Session, person: UserProfile) -> int:
    mine = db.query(Attachment).filter(Attachment.token.startswith(_prefix(person.object_id), autoescape=True)).all()
    for att in mine:
        attachments.discard(db, att)
    return len(mine)


def _ours(url: str) -> bool:
    """Nur ein Profilbild von Google – nie eine andere Adresse, die in dem Feld stehen könnte."""
    try:
        at = urlsplit(url)
        return at.scheme == "https" and at.netloc.endswith("." + _HOST) and "@" not in at.netloc
    except ValueError:
        return False


def _fetch(url: str) -> bytes:
    """Das Bild, gross genug (Google liefert sonst 96 px) – ohne Umleitung, mit Zeit- und Grössengrenze."""
    larger = re.sub(r"=s\d+(-c)?$", "=s400-c", url)
    out = bytearray()
    with httpx.stream("GET", larger, timeout=5, follow_redirects=False) as res:
        if res.status_code != 200:
            raise ValueError(f"HTTP {res.status_code}")
        for part in res.iter_bytes():
            out += part
            if len(out) > _MAX_BYTES:
                raise ValueError("zu gross")
    return bytes(out)


# ---------------------------------------------------------------------------
# Das Bild
# ---------------------------------------------------------------------------

def _is_tile(img) -> bool:
    """Die Buchstabenkachel: zwei Farben tragen fast das ganze Bild. Ein Foto auf weissem Grund hat eine häufige Farbe,
    das Gesicht aber hunderte."""
    small = img.resize((64, 64)).quantize(256).convert("RGB")
    seen: dict[tuple[int, ...], int] = {}
    for count, colour in small.getcolors(4096):
        key = tuple(c >> 4 for c in colour)
        seen[key] = seen.get(key, 0) + count
    return sum(sorted(seen.values())[-2:]) > 0.88 * 64 * 64


def _shape(edge: int):
    """Die Schräge mit runden Ecken als Maske – vierfach gezeichnet, dann verkleinert: glatte Kanten."""
    from PIL import Image, ImageDraw
    n = edge * 4
    r, s = _CORNER * n, (_SLANT - 0.6 * _CORNER) * n
    points = [(r + s, r), (n - r, r), (n - r - s, n - r), (r, n - r)]
    mask = Image.new("L", (n, n), 0)
    draw = ImageDraw.Draw(mask)
    draw.polygon(points, fill=255)
    draw.line([*points, points[0]], fill=255, width=round(2 * r))
    for x, y in points:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return mask.resize((edge, edge), Image.LANCZOS)


def slanted(raw: bytes) -> Optional[bytes]:
    """Ein Foto in der Schräge des Zeichens, durchsichtig daneben – ``None``, wenn es eine Buchstabenkachel ist."""
    from PIL import Image, ImageOps
    img = ImageOps.exif_transpose(attachments.open_picture(raw)).convert("RGB")
    if _is_tile(img):
        return None
    out = ImageOps.fit(img, (EDGE, EDGE), Image.LANCZOS, centering=(0.5, 0.35))
    out.putalpha(_shape(EDGE))
    buf = io.BytesIO()
    out.save(buf, "PNG", optimize=True)
    return buf.getvalue()
