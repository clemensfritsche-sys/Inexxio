"""►►► **Onshape – ein Teil übernehmen** (Etappe 3 von «3D statt Zeichnung»). ◄◄◄

Die Person fügt den Link eines Part Studios ein (wie er im Browser steht). Gelesen wird **immer
eine Version** – eine Version ändert sich nie, ein Arbeitsstand schon; ohne Wahl die neueste.
Daraus kommen: die Teile (Name, Teilenummer, Material), je Teil das **Hüllmass** (mm) und das
**Gewicht** – nur, wenn in Onshape ein Material gesetzt ist, und nur als Vorschlag –, und auf
Wunsch die **STEP-Datei** (AP242, mit den Massen), die dann ein gewöhnliches Dokument wird.

Anmeldung: der API-Schlüssel des Unternehmenskontos (``ONSHAPE_ACCESS_KEY`` ·
``ONSHAPE_SECRET_KEY``, Secret Manager) als HTTP-Basic – ohne ihn gibt es Onshape nicht
(``Unavailable``). Gelesen wird immer eine Version; **geschrieben wird nur eins**: nach der
Freigabe die Artikelnummer ans Teil («Part number», ``number_article``). Ein Blechteil gibt auf
Wunsch seine Abwicklung als DXF (``dxf``).
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session, aliased

from ..core.config import get_settings
from ..domain.errors import Invalid, NotFound, Rejected, Unavailable, Upstream
from ..models import Article, Log
from . import log

BASE = "https://cad.onshape.com"
#: Wie lange auf den STEP-Export gewartet wird – unter den 60 s des Hostings.
STEP_WAIT = 45

_LINK = re.compile(r"/documents/([0-9a-f]{24})/([wvm])/([0-9a-f]{24})/e/([0-9a-f]{24})")


@dataclass(frozen=True)
class Link:
    document: str
    kind: str      # w · v · m
    at: str        # Arbeitsstand, Version oder Mikroversion
    element: str   # das Part Studio


def configured() -> bool:
    s = get_settings()
    return bool(s.onshape_access_key and s.onshape_secret_key)


def parse(url: str) -> Link:
    """Der Link eines Part Studios – ``…/documents/<d>/w/<w>/e/<e>`` (auch ``v`` oder ``m``)."""
    m = _LINK.search(url or "")
    if not m:
        raise Invalid("Das ist kein Onshape-Link auf ein Part Studio – im Onshape-Fenster die "
                      "Adresse kopieren, während das Part Studio offen ist.", field="url")
    return Link(*m.groups())


def _client() -> httpx.Client:
    if not configured():
        raise Unavailable("Onshape ist nicht eingerichtet (API-Schlüssel fehlt).")
    return httpx.Client(base_url=BASE, timeout=30, follow_redirects=True,
                        auth=(get_settings().onshape_access_key, get_settings().onshape_secret_key),
                        headers={"Accept": "application/json;charset=UTF-8; qs=0.09"})


def _get(http: httpx.Client, path: str, **params: Any) -> Any:
    try:
        r = http.get(path, params=params or None)
    except httpx.HTTPError:
        raise Upstream("Onshape antwortet gerade nicht.")
    _check(r)
    return r.json()


def _check(r: httpx.Response, writing: bool = False) -> None:
    if r.status_code in (401, 403):
        raise Upstream("Onshape lässt nicht schreiben – braucht der API-Schlüssel das Recht "
                       "«Write» und das Dokument Bearbeiten für INEXXIO?" if writing else
                       "Onshape lässt den Schlüssel nicht herein – gehört das Dokument dem "
                       "Unternehmen INEXXIO bzw. ist es mit ihm geteilt?")
    if r.status_code == 404:
        raise NotFound("Dieses Dokument oder Part Studio gibt es in Onshape nicht.")
    if r.status_code >= 400:
        try:
            said = str(r.json().get("message") or "")[:160]
        except (ValueError, AttributeError):
            said = ""
        raise Upstream(f"Onshape weist ab ({r.status_code}{': ' + said if said else ''}).")


def _mm(v: Any) -> Optional[float]:
    return round(float(v) * 1000, 1) if isinstance(v, (int, float)) else None


def look(url: str, version: Optional[str] = None) -> dict:
    """►► **Was im Part Studio steht** – Versionen, die gewählte Version, je Teil Name,
    Teilenummer, Material, Hüllmass und (mit Material) Gewicht. ◄◄"""
    link = parse(url)
    with _client() as http:
        doc = _get(http, f"/api/v10/documents/{link.document}")
        versions = sorted(_get(http, f"/api/v10/documents/d/{link.document}/versions"),
                          key=lambda v: v.get("createdAt") or "", reverse=True)
        versions = [v for v in versions if v.get("name") != "Start"] or versions
        if not versions:
            raise Invalid("Das Dokument hat noch keine Version – in Onshape zuerst eine Version "
                          "anlegen (sie ändert sich nie mehr).", field="url")
        chosen = next((v for v in versions if v["id"] == version), None) if version else versions[0]
        if chosen is None:
            raise Invalid("Diese Version gibt es im Dokument nicht.", field="version")
        at = f"/d/{link.document}/v/{chosen['id']}/e/{link.element}"
        parts = []
        found = _get(http, f"/api/v10/parts{at}", includeFlatParts="true")
        # Ein Blechteil bringt seine Abwicklung als eigenen Körper mit («Flat pattern of …»)
        flat = {p.get("unflattenedPartId") for p in found if p.get("isFlattenedBody")}
        for p in found:
            if p.get("isFlattenedBody"):
                continue
            pid = p["partId"]
            box = _get(http, f"/api/v10/parts{at}/partid/{pid}/boundingboxes")
            mass = _get(http, f"/api/v10/parts{at}/partid/{pid}/massproperties")
            body = (mass.get("bodies") or {}).get(pid) or {}
            kg = (body.get("mass") or [None])[0] if body.get("hasMass") else None
            size = [(_mm(box.get(f"high{a}")) or 0) - (_mm(box.get(f"low{a}")) or 0) for a in "XYZ"]
            parts.append({
                "id": pid, "name": p.get("name") or pid, "number": p.get("partNumber") or None,
                "material": (p.get("material") or {}).get("displayName") or None,
                "size": [round(s, 1) for s in size],
                "mass_kg": round(float(kg), 3) if isinstance(kg, (int, float)) else None,
                "dxf": pid in flat,
            })
    return {"document": doc.get("name") or link.document, "element": link.element,
            "versions": [{"id": v["id"], "name": v.get("name") or v["id"],
                          "at": v.get("createdAt")} for v in versions],
            "version": chosen["id"], "parts": parts}


def _wait(http: httpx.Client, poll: str, until: float) -> dict:
    """Auf einen Export warten – bis fertig, gescheitert oder die Zeit um ist."""
    while True:
        state = _get(http, poll)
        if state.get("requestState") in ("DONE", "FAILED"):
            return state
        if time.monotonic() > until:
            raise Upstream("Onshape braucht für den Export zu lange – gleich noch einmal.")
        time.sleep(1.5)


def _export(http: httpx.Client, link: Link, start: str, body: dict, poll: str,
            until: float) -> bytes:
    """►► Ein Export von Onshape: anstossen, warten, die Datei holen. ◄◄"""
    try:
        r = http.post(start, json=body)
    except httpx.HTTPError:
        raise Upstream("Onshape antwortet gerade nicht.")
    _check(r)
    try:
        info = r.json()
    except ValueError:
        info = None
    job = (info.get("id") or info.get("jobId")) if isinstance(info, dict) else None
    if not job:
        # Onshape nahm den Auftrag an, nannte aber keinen – sein Wortlaut hilft weiter.
        said = (info.get("message") if isinstance(info, dict) else None) or r.text[:200]
        raise Upstream(f"Onshape hat den Export nicht angenommen ({said or 'ohne Antwort'}).")
    state = _wait(http, f"{poll}/{job}", until)
    if state.get("requestState") == "FAILED":
        raise Upstream(f"Onshape konnte das Teil nicht ausgeben "
                       f"({state.get('failureReason') or 'ohne Grund'}).")
    fid = (state.get("resultExternalDataIds") or [None])[0]
    if not fid:
        raise Upstream("Onshape hat keine Datei geliefert.")
    try:
        data = http.get(f"/api/v10/documents/d/{link.document}/externaldata/{fid}",
                        headers={"Accept": "application/octet-stream"})
    except httpx.HTTPError:
        raise Upstream("Onshape antwortet gerade nicht.")
    _check(data)
    return data.content


def step(url: str, version: str, part: str) -> bytes:
    """►► **Die STEP-Datei eines Teils** (AP242, mit Massen) – exportiert von Onshape, nicht
    gespeichert. ◄◄"""
    link = parse(url)
    at = f"/d/{link.document}/v/{version}/e/{link.element}"
    with _client() as http:
        return _export(http, link, f"/api/v10/partstudios{at}/translations", {
            "formatName": "STEP", "partIds": part, "storeInDocument": False,
            "stepVersionString": "AP242", "includeExportIds": True},
            "/api/v10/translations", time.monotonic() + STEP_WAIT)


def dxf(url: str, version: str, part: str) -> bytes:
    """►► **Die Abwicklung eines Blechteils als DXF** (mm) – für den Laser. ◄◄

    Onshape führt die Abwicklung als eigenen Körper (``isFlattenedBody``). Die heutige
    Übersetzung kann sie nicht immer ausgeben; dann der ältere Export, den Onshape dafür
    selbst empfiehlt (Forum, 2024) – beides unter derselben Zeitgrenze."""
    link = parse(url)
    at = f"/d/{link.document}/v/{version}/e/{link.element}"
    until = time.monotonic() + STEP_WAIT
    with _client() as http:
        bodies = _get(http, f"/api/v10/parts{at}", includeFlatParts="true")
        flat = next((p["partId"] for p in bodies
                     if p.get("isFlattenedBody") and p.get("unflattenedPartId") == part), None)
        if flat is None:
            raise Invalid("Dieses Teil ist kein Blechteil – es hat keine Abwicklung.", field="part")
        # Drei Wege, der erste, der liefert, gilt: die Abwicklung selbst · das Teil, von Onshape
        # abgewickelt · der ältere Export. Scheitern alle, nennt der Satz jeden Grund.
        flags = {"formatName": "DXF", "storeInDocument": False, "flatten": True,
                 "sheetMetalFlat": True, "includeBendCenterlines": True, "units": "millimeter"}
        tries = [
            (f"/api/v10/partstudios{at}/translations", {**flags, "partIds": flat}, "/api/v10/translations"),
            (f"/api/v10/partstudios{at}/translations", {**flags, "partIds": part}, "/api/v10/translations"),
            (f"/api/documents{at}/export", {
                "format": "DXF", "partIds": flat, "storeInDocument": False, "version": "2013",
                "flatten": True, "sheetMetalFlat": True, "includeBendCenterlines": True,
                "includeSketches": False, "units": "millimeter", "view": "top"}, "/api/translations"),
        ]
        why: list[str] = []
        for start, body, poll in tries:
            try:
                return _export(http, link, start, body, poll, until)
            except Rejected as e:     # dieser Weg geht nicht – der nächste vielleicht
                why.append(str(e))
        raise Upstream("Keine Abwicklung aus Onshape – " + " · ".join(dict.fromkeys(why)))


def write_number(url: str, part: str, number: str) -> None:
    """►► **Die Artikelnummer ans Teil in Onshape** (Eigenschaft «Part number»). ◄◄
    Geschrieben wird im Arbeitsstand (eine Version ist unveränderlich) – dasselbe Teil hat dort
    dieselbe Kennung. Steht sie schon da, geschieht nichts."""
    link = parse(url)
    with _client() as http:
        ws = link.at if link.kind == "w" else (
            _get(http, f"/api/v10/documents/{link.document}").get("defaultWorkspace") or {}).get("id")
        if not ws:
            raise Upstream("Onshape nennt keinen Arbeitsstand für dieses Dokument.")
        path = f"/api/v10/metadata/d/{link.document}/w/{ws}/e/{link.element}/p/{part}"
        prop = next((p for p in _get(http, path).get("properties") or []
                     if p.get("name") == "Part number"), None)
        if prop is None:
            raise Upstream("Onshape zeigt am Teil kein Feld «Part number».")
        if prop.get("value") == number:
            return
        try:
            r = http.post(path, json={"jsonType": "metadata-part", "partId": part, "properties": [
                {"propertyId": prop["propertyId"], "value": number}]})
        except httpx.HTTPError:
            raise Upstream("Onshape antwortet gerade nicht.")
        _check(r, writing=True)


# ─── Am Artikel: die Nummer zurück nach Onshape ─────────────────────────────────────────
#: Ereignisse am Artikel: aus Onshape übernommen (``url``, ``part``) · Nummer dort geschrieben.
LINKED, NUMBERED = "onshape.linked", "onshape.numbered"
Log_ = aliased(Log)


def _last_link(db: Session, article: int) -> Optional[Log]:
    return (db.query(Log).filter(Log.event == LINKED, Log.object_id == article)
            .order_by(Log.id.desc()).first())


def number_article(db: Session, article: int, url: Optional[str] = None,
                   part: Optional[str] = None) -> Optional[str]:
    """►► **Die Artikelnummer ans Teil schreiben** – gleich nach der Freigabe (mit ``url`` und
    ``part``: die Verbindung wird festgehalten) oder als «Nochmal» (ohne: die festgehaltene).
    Scheitert Onshape, bleibt die Verbindung stehen und ist eine Aufgabe (``pending``); der
    Grund kommt als Satz zurück, nie als Fehler – die Freigabe ist ja geschehen. ◄◄"""
    if db.query(Article.id).filter(Article.object_id == article).first() is None:
        raise NotFound(f"Einen Artikel {article} gibt es nicht.")
    if url and part:
        parse(url)
        log.event(db, LINKED, article, {"url": url, "part": part})
    else:
        last = _last_link(db, article)
        if last is None:
            raise NotFound(f"Der Artikel {article} kam nicht aus Onshape.")
        url, part = last.payload["url"], last.payload["part"]
    try:
        write_number(url, part, str(article))
    except Rejected as e:
        return str(e)
    log.event(db, NUMBERED, article, {"part": part})
    return None


def numbered(db: Session, article: int) -> Optional[bool]:
    """Steht die Nummer in Onshape? ``None``: der Artikel kam nicht aus Onshape."""
    last = _last_link(db, article)
    if last is None:
        return None
    return db.query(Log.id).filter(Log.event == NUMBERED, Log.object_id == article,
                                   Log.id > last.id).first() is not None


def pending(db: Session) -> list[tuple[int, Optional[int], datetime]]:
    """Artikel, deren Nummer noch nicht in Onshape steht – (Artikel, wer verband, seit)."""
    later = (db.query(Log.id).filter(Log.event == NUMBERED, Log.object_id == Log_.object_id,
                                     Log.id > Log_.id).exists())
    newest = (db.query(Log.id).filter(Log.event == LINKED, Log.object_id == Log_.object_id,
                                      Log.id > Log_.id).exists())
    return [(r.object_id, r.actor_id, r.at) for r in
            db.query(Log_).filter(Log_.event == LINKED, ~later, ~newest).all()]
