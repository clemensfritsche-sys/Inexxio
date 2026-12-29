"""►►► **Das Foto in der Unterschrift – eine eigene Kopie, in der Schräge des Hauses.** ◄◄◄ (U98, U123)

►► **Das Bild gehört zum Namen** (Inhaber 29.12.2026): unterschreibt ein Mensch, steht sein Foto da, auch in einer Mail von
info@; ohne eigenes Foto und wenn die Firma unterschreibt das Zeichen von INEXXIO (``mail_layout.SIGNET``). ◄◄

* **Das Foto pflegt die Person bei Google**, sonst nirgends: setzen kann es das ERP dort nicht. Wer sein Postfach verbunden
  hat, dessen Konto fragt der Takt nach dem Bild (``_follow``) – die Anmeldung liefert ein geändertes nicht verlässlich.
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
import time
from typing import Optional
from urllib.parse import urlsplit

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core import clock, signed
from ..core.config import get_settings
from ..domain import communication as dc
from ..domain import policy
from ..models import Attachment, UserProfile
from . import attachments, log, tick

PATH = "/api/v1/mail/portrait/"
#: In der Mail 50 px wie das Zeichen (``mail_layout.SIGNET_SIZE``), dreifach gerechnet; Schräge und Ecken wie dort
#: (``website/scripts/make-assets.mjs`` ``signetPoints``), in Teilen der Kante.
EDGE = 150
_SLANT, _CORNER = 13.3 / 50, 3 / 50
_HOST = "googleusercontent.com"
_MAX_BYTES = 5_000_000
_NAME = re.compile(r"p[0-9a-f]{16}-[0-9a-f]{32}")
#: So lang sind der Teil der Person und der ganze Name.
_PREFIX, _LENGTH = 18, 50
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
    """Das Bild bei Google nachlesen, fehlende Kopien des Personals holen, die aller anderen löschen."""
    staff = db.query(UserProfile).filter(UserProfile.role.in_(policy.STAFF_ROLES)).all()
    gone = _forget_others(db, staff)
    db.commit()
    changed = sum(_follow(db, p) for p in staff if time.monotonic() < deadline)
    db.commit()
    todo = [p.object_id for p in staff if _missing(db, p)]
    ran = tick.each(db, todo, _fetch_one, deadline, what="portrait", failed=_failed)
    return {"changed": changed, "fetched": sum(ran.done), "forgotten": gone, "failed": ran.failed}


def follows_mailbox(db: Session, person: UserProfile) -> bool:
    """Sagt das verbundene persönliche Postfach, welches Bild gilt? Dann schreibt die Anmeldung es nicht
    (``core/auth``) – sonst wechselten zwei Quellen es hin und her."""
    from . import mailbox
    return mailbox.active(db, dc.person(person.object_id)) is not None


def _follow(db: Session, person: UserProfile) -> bool:
    """Das Bild des Google-Kontos hinter dem persönlichen Postfach übernehmen; keine Antwort ändert nichts."""
    from . import mailbox
    mb = mailbox.active(db, dc.person(person.object_id))
    url = mailbox.picture_url(mb) if mb is not None else None
    if not url or url == person.photo_url:
        return False
    person.photo_url = url
    return True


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


def _forget_others(db: Session, staff: list[UserProfile]) -> int:
    """Die Kopien, die niemandem vom heutigen Personal gehören – auch die von jemandem ohne eigenes Postfach."""
    keep = {_prefix(p.object_id) for p in staff}
    found = db.query(Attachment).filter(Attachment.token.startswith("p"), func.length(Attachment.token) == _LENGTH).all()
    gone = [a for a in found if _NAME.fullmatch(a.token) and a.token[:_PREFIX] not in keep]
    for att in gone:
        attachments.discard(db, att)
    return len(gone)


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
