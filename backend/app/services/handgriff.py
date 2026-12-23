"""►►► **Der Handgriff – alles, was das ERP kann, durch dieselbe Tür wie ein Klick.** ◄◄◄
(Projektakte, Phase 5 §6.3 und §7)

Ein Handgriff ist ein vorbereiteter Aufruf **genau einer Handlung** des ERP: Methode, Pfad,
Werte. Ausgeführt wird die **echte Route** – im selben Prozess über ASGI, mit den Rechten der
Person (``core/auth.ACTING``) und denselben Prüfungen. Es gibt keinen zweiten Weg daneben.

* **Welche Handlungen** ein Handgriff sein können, folgt aus der Route selbst, ohne Liste
  (``operations``): sie schreibt (nicht ``GET``), verlangt Personal (``require_employee`` oder
  ``require_admin``) und nimmt JSON. Eine Route mit Datei braucht die Hand. Der Assistent
  bereitet nichts an sich selbst vor (Routen aus ``routers/assistant``), und nichts an der
  Anmeldung von Claude (``routers/mcp``).
* **Probelauf** (``call(..., probe=True)``): in eigener Sitzung ganz durch, dann verworfen.
  Was dabei nach aussen ginge oder zwischendurch speicherte, gibt ``NeedsHand``
  (``core/outside``).
* **Ausführen** (``call(..., probe=False, done=…)``): derselbe Weg; ``done`` schreibt in
  **derselben** Transaktion das Ereignis ``handgriff.done`` – ein eindeutiger Index macht
  «genau einmal».
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Any, Callable, Optional

import httpx
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..core import locks, outside
from ..core.actor import act
from ..core.database import AMBIENT, SessionLocal
from ..models import UserProfile
from . import log
from ..domain.errors import Conflict, NotFound
from ..domain import communication as dc
from ..domain import policy

#: Was eine Handlung höchstens an Beschreibung mitbringt (Tokens sind Geld).
_SUMMARY = 300


@dataclass(frozen=True)
class Operation:
    """Eine Handlung des ERP, wie die KI sie sieht – aus der Route abgeleitet."""
    name: str
    method: str
    path: str
    summary: str
    admin: bool
    hand: bool                      # nimmt eine Datei – geht nur mit der Hand
    schema: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)

    #: Entsteht erst im Entwurf (``x-draft`` an der Route, z. B. Verfassen: sie selbst speichert
    #: nichts) – geprobt wird sie, «Übernehmen» gibt es nicht, nur «Entwurf öffnen».
    draft: bool = False

    #: Privat (``policy.PRIVATE_ROUTE`` an der Route): nur die Person und der Admin – nie
    #: Wissen (``private_patterns``).
    private: bool = False

    #: **Hat ein eigenes Formular mit Vorschau** (Offerte, Rechnung, Fassung …): der Vorschlag führt
    #: dorthin, «Übernehmen» gibt es nicht – niemand stellt ein Papier, das er nicht sah.
    form: bool = False

    @property
    def key(self) -> str:
        return f"{self.method} {self.path}"

    @property
    def in_draft(self) -> bool:
        """Geht nur im Entwurf – mit Datei oder als Entwurf an der Route."""
        return self.hand or self.draft


@dataclass
class Outcome:
    """Was ein Aufruf ergab: ``ok`` (2xx), sonst ``detail`` – der Satz der Route; ``hand`` =
    braucht die Person selbst (``NeedsHand``)."""
    status: int
    data: Any = None
    detail: str = ""
    hand: str = ""
    #: Die Art der Abweisung (``{code}`` der Antwort) – ``unknown_field`` heisst: ein Feld, das
    #: es an dieser Handlung nicht gibt; das ergänzt niemand im Entwurf (``incomplete``).
    code: str = ""
    #: Je Feld der Satz (422) – die Karte zeigt ihn am Wert, die KI fragt danach.
    fields: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300 and not self.hand


# ---------------------------------------------------------------------------
# Die Handlungen – aus den Routen
# ---------------------------------------------------------------------------

def _calls(dependant) -> set[Callable]:
    out: set[Callable] = set()
    for d in dependant.dependencies:
        out.add(d.call)
        out |= _calls(d)
    return out


def _first_sentence(doc: str) -> str:
    text = re.sub(r"[►◄*`]", "", " ".join((doc or "").split()))
    return text.strip()[:_SUMMARY]


@lru_cache(maxsize=2)
def _routes(reading: bool) -> tuple[Operation, ...]:
    """Die Routen des Personals – schreibende (``reading=False``) oder lesende (``GET``)."""
    from fastapi.routing import APIRoute, iter_route_contexts

    from ..core.auth import get_current_user, require_admin, require_employee
    from ..main import app
    spec = app.openapi()
    found: list[Operation] = []
    for c in iter_route_contexts(app.routes):
        route = c.route
        methods = set(c.methods or ()) - {"HEAD"}
        if not isinstance(route, APIRoute) or not methods or (methods <= {"GET"}) != reading:
            continue
        # Das Gespräch selbst, die Anmeldung von Claude, der Zugang einer Person (Passkeys,
        # Verbindungen) und Onshape (liefert die rohe STEP-Datei – die KI liest nur die
        # Zusammenfassung eines Dokuments; «Nummer nach Onshape» an einer Fassung geht nach
        # aussen und lässt sich nicht proben) sind keine Handlungen der KI.
        if route.endpoint.__module__.endswith(("routers.assistant", "routers.mcp", "routers.access",
                                               "routers.passkey", "routers.onshape",
                                               "routers.recordings")) \
                or c.path.endswith("/onshape"):
            continue
        # Was eine Maschine ist, ob ihre Unterlagen stimmen und die Erklärung selbst: das sagt ein Mensch.
        if not reading and "/conformity" in c.path:
            continue
        calls = _calls(route.dependant)
        # Lesen darf die KI, was jedes Personal darf – nur Admin ist für sie nicht lesbar. Eine
        # lesende Route für JEDE angemeldete Person (der Auftrag: ein Partner sieht sein Modul)
        # zeigt dem Personal erst recht alles – sie zählt mit (Testlauf 29.11.2026, B26: Claude
        # fand den Auftrag, konnte ihn aber nicht öffnen).
        # Schreiben ebenso (B29): eine ERP-Route, die jede angemeldete Person ruft (die Handlung am
        # Beleg – auch die Gegenpartei handelt dort, `can` ist das Tor), kann das Personal erst
        # recht; ausgeführt wird sie ohnehin mit den Rechten der Person. Die Selbstbedienung
        # (`/auth/…`) bleibt aussen vor – sie ist die eigene Sache der Person.
        open_to_all = get_current_user in calls and require_admin not in calls
        staff = require_employee in calls or (
            open_to_all and (reading or c.path.startswith("/api/v1/erp/")))
        if not staff and (reading or require_admin not in calls):
            continue
        method = sorted(methods)[0]
        op = spec["paths"].get(c.path, {}).get(method.lower(), {})
        content = (op.get("requestBody") or {}).get("content") or {}
        # Mit Datei (multipart): die Felder der Form – sie sagen selbst, was ein Vorschlag trägt
        # (statt der Bytes den Schlüssel der Datei im Korb).
        body = content.get("application/json") or content.get("multipart/form-data") or {}
        schema = (_resolve({"parameters": op.get("parameters") or []}, spec) if reading else
                  _resolve(body.get("schema") or {}, spec))
        found.append(Operation(
            name=route.name, method=method, path=c.path,
            summary=_first_sentence(route.endpoint.__doc__ or op.get("summary") or ""),
            admin=require_admin in calls and require_employee not in calls,
            hand=bool(content) and "application/json" not in content,
            schema=schema, draft=bool(op.get("x-draft")), private=bool(op.get("x-private"))))
    return tuple(found) if reading else _proposable(found)


#: Was im Entwurf eines Dokuments entsteht – die zwei Handlungen mit Datei oder ohne Speichern, für
#: die es einen Entwurf gibt (``capture-context.DRAFTS``).
_IN_DRAFT = ("POST /api/v1/erp/documents", "POST /api/v1/erp/documents/compose")
#: Anlegen, wofür das ERP eine Maske hat: der Vorschlag füllt sie aus.
_MASKS = ("POST /api/v1/erp/records", "POST /api/v1/admin/companies", "POST /api/v1/erp/templates",
          "POST /api/v1/erp/orders", "POST /api/v1/erp/articles", *_IN_DRAFT)
_MESSAGES = "POST /api/v1/erp/messages"


def _proposable(found: list[Operation]) -> tuple[Operation, ...]:
    """►► **Nur, was ein Vorschlag werden kann.** ◄◄ Eine Vorschau, ein Upload oder ein
    Zwischenschritt speichert nichts oder braucht die Hand – als Vorschlag endete er im Nichts. Wozu
    es eine Vorschau gibt oder was deren Prüfsumme verlangt, ist als ``form`` erkannt."""
    looks = {o.path for o in found if o.in_draft}
    return tuple(replace(o, schema=_with_file(o.schema) if o.hand else o.schema,
                         form=f"{o.path}/preview" in looks or o.path.endswith("/versions")
                         or "checksum" in json.dumps(o.schema))
                 for o in found if (not o.in_draft or o.key in _IN_DRAFT) and not o.path.endswith(_BY_HAND))


#: Nie ein Vorschlag: eine Vorschau; das Verbinden eines Postfachs (Zustimmung bei Google); Geld auf eine Karte
#: zurück (der Dialog trägt den Schlüssel, der es genau einmal macht).
_BY_HAND = ("/preview", "/connect", "/card-refunds")


def _with_file(schema: dict[str, Any]) -> dict[str, Any]:
    """Die Form einer Route mit Datei, wie ein Vorschlag sie trägt: statt der Datei ihr Schlüssel (``file``)."""
    props = dict(schema.get("properties") or {})
    said = (props.pop("files", None) or {}).get("description", "")
    return {**schema, "properties": {"file": {"type": "string", "description": said}, **props},
            "required": [r for r in schema.get("required") or [] if r != "files"]}


#: Was an einem Pfad lesbar ist und darum auf der Karte steht – mit seinem Wort; eine Nummer nennt ihren Datensatz.
PATH_WORDS = {"n": "Schritt", "month": "Monat", "year": "Jahr", "area": "Gebiet", "item": "Punkt",
              "piece": "Stück", "document": "Dokument"}
#: Ein Papier oder ein Betrag, der so nicht auf der Karte steht (Rechtstexte aus der Vorlage, QST-Abrechnung,
#: Auftrag zum Verschrotten, Einfuhr).
_PAPERS = ("/documents/template", "/qst", "/scrap/paper", "/money/imports")


def _shows_all(op: Operation) -> bool:
    """►► **Kann die Karte zeigen, was geschieht?** ◄◄ Nicht, wenn die Handlung keinen einzigen Wert trägt (eine
    Mail neu senden, eine Firma schliessen, ein Papier erstellen) oder nur eine innere Kennung sagt, was sie trifft
    (diese Zahlung, diese Position). Eine Änderung zeigt die Zeile selbst (``_now``)."""
    if not (op.schema.get("properties") or {}) or op.path.endswith(_PAPERS):
        return False
    inner = set(re.findall(r"{(\w+)}", op.path)) - {"object_id", *PATH_WORDS}
    return not inner or op.method in ("PATCH", "PUT")


def opens(op: Optional[Operation], body: Any) -> str:
    """►►► **Wo ein Vorschlag entschieden wird** – EINE Regel für Karte und «Übernehmen». ◄◄◄
    ``take``: die Karte zeigt alles (``_shows_all``), «Übernehmen» führt aus. ``draft``: die Maske bzw. die Eingabe
    öffnet ausgefüllt. ``form``: das Formular mit Vorschau am Datensatz."""
    if op is None:
        return "take"
    if op.key == _MESSAGES:             # was hinausgeht, liest der Mensch in der Eingabe
        channel = str(body.get("channel") or "") if isinstance(body, dict) else ""
        return "take" if channel in dc.CHANNELS else "draft"
    if op.key in _MASKS:
        return "draft"
    return "form" if op.form or not _shows_all(op) else "take"


def operations() -> tuple[Operation, ...]:
    """►►► **Alle Handlungen, die ein Handgriff sein können** – abgeleitet, nie gepflegt: sie
    schreiben, verlangen Personal und nehmen JSON (mit Datei: nur von Hand). ◄◄◄"""
    return _routes(False)


def reads() -> tuple[Operation, ...]:
    """►►► **Alles, was das ERP jedem Personal zeigt** – die lesenden Routen (``GET``), die die KI
    mit ``look`` abruft. Abgeleitet wie ``operations``; Admin-Routen sind für sie nicht lesbar. ◄◄◄"""
    return _routes(True)


def _resolve(schema: Any, spec: dict[str, Any], depth: int = 0) -> Any:
    """``$ref`` aufgelöst – die Felder einer Handlung stehen an einer Stelle."""
    if depth > 6:
        return {}
    if isinstance(schema, dict):
        if "$ref" in schema:
            name = schema["$ref"].rsplit("/", 1)[-1]
            return _resolve(spec["components"]["schemas"].get(name, {}), spec, depth + 1)
        return {k: _resolve(v, spec, depth) for k, v in schema.items()
                # Nur die Überschrift des Schemas fällt weg – ein FELD namens «title» bleibt.
                if k != "title" or not isinstance(v, str)}
    if isinstance(schema, list):
        return [_resolve(v, spec, depth) for v in schema]
    return schema


def operation(key: str) -> Optional[Operation]:
    """Eine Handlung über ihren Schlüssel «METHODE /pfad/{platzhalter}» – eindeutig, anders
    als der Funktionsname; lesend oder schreibend."""
    return next((o for o in (*operations(), *reads()) if o.key == key), None)


#: Ein Pfad mit Punkt-Teilen, Abfrage, Anker oder Kodierung könnte nach dem Normalisieren eine
#: andere Route treffen als die geprüfte – er ist keine Handlung.
_UNSAFE = re.compile(r"(^|/)\.{1,2}(/|$)|//|[?#%\\]")


def operation_for(method: str, path: str, among: Optional[tuple[Operation, ...]] = None
                  ) -> Optional[Operation]:
    """Die Handlung zu einem konkreten Aufruf (``POST /api/v1/erp/messages``) – unter den
    schreibenden, oder unter ``among``."""
    if _UNSAFE.search(path):
        return None
    for o in among if among is not None else operations():
        if o.method == method.upper() and re.match(_pattern(o), path):
            return o
    return None


def _pattern(o: Operation) -> str:
    """Der Pfad einer Handlung als Muster – ein Platzhalter steht für einen Teil (auch in SQL)."""
    return "^" + re.sub(r"\{[^}]+\}", "[^/]+", o.path) + "$"


def path_values(o: Operation, path: str) -> list[tuple[str, str]]:
    """Was in diesem Aufruf für jeden Platzhalter des Pfads steht."""
    found = re.match(re.sub(r"\{[^}]+\}", "([^/]+)", o.path) + "$", path)
    return list(zip(re.findall(r"{(\w+)}", o.path), found.groups())) if found else []


def private_patterns() -> list[str]:
    """►► **Die Pfade der privaten Handlungen** als Muster (``policy.PRIVATE_ROUTE``) – EINE
    Liste für ``memory`` (nie Wissen). ◄◄"""
    return [_pattern(o) for o in operations() if o.private]


#: Alltagswörter, die in keiner Route stehen → womit gesucht wird.
_EVERYDAY = {
    "wareneingang": "stücke entstehen eingang", "lieferung": "eingang lieferschein", "telefonnummer": "telefon",
    "natel": "telefon", "handy": "telefon", "mail": "nachricht mail", "email": "nachricht mail",
    "brief": "verfassen papier", "vertrag": "verfassen papier", "angebot": "offerte", "quote": "offerte",
    "kunde": "person", "kundin": "person", "lieferant": "person firma", "kontakt": "person",
    "bestellung": "auftrag", "reparatur": "auftrag", "umlagern": "umlagern", "lager": "umlagern stück",
    "ferien": "absenz", "krank": "absenz", "stempeln": "kommen gehen", "termin": "termin",
}


def _hits(term: str, text: str) -> bool:
    """Trifft ein Wort? Auch gebeugt («Artikels», «ändern»/«Änderung»): der Stamm genügt."""
    return term in text or (len(term) > 6 and term[:-2] in text)


def find(words: str, limit: int = 12) -> list[Operation]:
    """Die Handlungen, die zu den Wörtern passen – Name, Satz und Pfad zählen mehr als die Felder;
    Alltagswörter («Wareneingang») sind übersetzt. Die KI schlägt nach, statt alle in jeder Anfrage
    mitzubekommen."""
    asked = [t for t in re.split(r"\W+", words.lower()) if len(t) > 2]
    terms = [x for t in asked for x in dict.fromkeys([t, *_EVERYDAY.get(t, "").split()])]
    scored = []
    for o in (*operations(), *reads()):
        text = f"{o.name} {o.summary} {o.path}".lower()
        deep = json.dumps(o.schema, ensure_ascii=False).lower() if terms else ""
        points = sum(3 if _hits(t, text) else 1 if _hits(t, deep) else 0 for t in terms)
        if points or not terms:
            scored.append((-points, o.key, o))
    return [o for *_k, o in sorted(scored, key=lambda s: s[:2])[:limit]]


def unknown(op: Operation, body: Any) -> str:
    """►►► **Ein Feld, das es an dieser Handlung nicht gibt** – der Satz mit den Namen, die es gibt,
    oder leer. ◄◄◄ Die Prüfung der Route verwirft Unbekanntes still: der Vorschlag gelänge, und der
    Wert wäre weg. Geprüft wird auch verschachtelt, gegen das Schema, das die KI liest."""
    if body in (None, {}, []):
        return ""
    if not op.schema:
        return f"«{op.key}» nimmt keine Werte."
    return _unknown_in(op.schema, body, "")


def _unknown_in(schema: dict[str, Any], value: Any, at: str) -> str:
    if isinstance(value, dict) and set(value) == {"$handgriff"}:
        return ""
    ways = schema.get("anyOf") or schema.get("oneOf")
    if ways:
        kind = [w for w in ways if w.get("type") == ("object" if isinstance(value, dict) else "array")
                and (isinstance(value, (dict, list)))]
        found = [_unknown_in(w, value, at) for w in kind]
        return min(found, key=len) if found else ""
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        return next((p for i, v in enumerate(value)
                     if (p := _unknown_in(schema["items"], v, f"{at}{i}."))), "")
    props = schema.get("properties")
    if not isinstance(value, dict) or not isinstance(props, dict) or schema.get("additionalProperties"):
        return ""
    wrong = [k for k in value if k not in props]
    if wrong:
        names = ", ".join(f"«{at}{k}»" for k in wrong)
        return f"{names} gibt es hier nicht. Möglich sind: {', '.join(props)}."
    return next((p for k, v in value.items() if (p := _unknown_in(props[k], v, f"{at}{k}."))), "")


# ---------------------------------------------------------------------------
# Aufrufen
# ---------------------------------------------------------------------------

def _request(method: str, path: str, body: Any, params: Optional[dict[str, Any]] = None
             ) -> httpx.Response:
    """Die Route über ASGI aufrufen – in einer eigenen Ereignisschleife dieses Threads; der
    Kontext (Sitzung, Person, Probelauf) reist mit."""
    from ..main import app

    async def go() -> httpx.Response:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://handgriff") as c:
            return await c.request(method, path, json=body if body is not None else None,
                                   params=params or None)
    return asyncio.run(go())


def _outcome(res: httpx.Response) -> Outcome:
    """Die Antwort einer Route – mit Satz, Art und (422) dem Satz je Feld."""
    try:
        data = res.json()
    except ValueError:
        data = None
    if res.is_success:
        return Outcome(res.status_code, data)
    if not isinstance(data, dict):
        return Outcome(res.status_code, detail=res.reason_phrase)
    detail = said(data.get("detail"))
    fields = data.get("fields") or ({data["field"]: detail} if data.get("field") else {})
    return Outcome(res.status_code, None, detail, str(data.get("hand") or ""),
                   str(data.get("code") or ""), {str(k): str(v) for k, v in fields.items()})


def said(detail: Any) -> str:
    """Der Satz einer Abweisung – auch die Liste, die die Prüfung der Werte liefert (422):
    «feld: was nicht stimmt» je Fehler."""
    if isinstance(detail, list):
        parts = []
        for e in detail:
            if isinstance(e, dict):
                where = ".".join(str(x) for x in (e.get("loc") or [])[1:]) or "Werte"
                parts.append(f"{where}: {e.get('msg') or ''}".strip())
        return "; ".join(parts)[:600]
    return str(detail or "")


def look(path: str, params: Optional[dict[str, Any]] = None,
         viewer: Optional[UserProfile] = None, db: Optional[Session] = None) -> Outcome:
    """►►► **Lesen, was das ERP zeigt** – eine lesende Route, durch dieselbe Tür wie ein Klick,
    als ``viewer`` – die Person, für die die KI arbeitet (ihre Rechte, ihr Schloss); ohne sie als
    ``ai_tools.reader`` (nur Offenes), nie mit mehr. In eigener Sitzung – oder in ``db`` hinter
    einem Sicherungspunkt (sieht, was diese Sitzung sieht) –, danach verworfen und ohne Weg
    nach aussen: ein Lesepfad, der nebenbei schreibt, hinterlässt nichts. ◄◄◄"""
    from ..core.auth import ACTING
    from .ai_tools import reader
    op = operation_for("GET", path, reads())
    if op is None:
        return Outcome(400, detail=f"«GET {path}» ist nichts, was das ERP zeigt.")
    names = [p["name"] for p in op.schema.get("parameters") or [] if p.get("in") == "query"]
    wrong = [k for k in params or {} if k not in names]
    if wrong:       # ein erfundener Filter fiele still weg – und die KI hielte die Liste für gefiltert
        return Outcome(400, detail=(f"«{', '.join(wrong)}» ist hier keine Abfrage. Möglich: "
                                    f"{', '.join(names) or 'keine'}."), code="unknown_field")
    own = db is None
    if own:
        db = SessionLocal()
        act(db, "ai", viewer.object_id if viewer is not None else None, "handgriff")
    point = None if own else db.begin_nested()
    tokens = (AMBIENT.set(db), ACTING.set(viewer or reader()))
    try:
        with outside.probe():
            res = _request("GET", path, None, {k: v for k, v in (params or {}).items() if v is not None})
        return _outcome(res)
    finally:
        AMBIENT.reset(tokens[0])
        ACTING.reset(tokens[1])
        if own:
            db.rollback()
            db.close()
        elif point.is_active:
            point.rollback()


@dataclass(frozen=True)
class Step:
    """Ein Aufruf einer Handlung; ``ref`` = der Handgriff, dessen Nummer spätere Schritte
    einsetzen (``{"$handgriff": ref}``)."""
    method: str
    path: str
    body: Any = None
    ref: Optional[int] = None


class Waiting(Exception):
    """Ein Platzhalter ``{"$handgriff": n}`` zeigt auf einen Handgriff ohne Nummer."""


def fill(value: Any, results: dict[int, int]) -> Any:
    """►► **Platzhalter einsetzen** – ``{"$handgriff": n}`` wird die Nummer, die Handgriff
    ``n`` angelegt hat (Regel 2: aufeinander aufbauen). ◄◄"""
    if isinstance(value, dict):
        if set(value) == {"$handgriff"}:
            ref = int(value["$handgriff"])
            if ref not in results:
                raise Waiting(ref)
            return results[ref]
        return {k: fill(v, results) for k, v in value.items()}
    if isinstance(value, list):
        return [fill(v, results) for v in value]
    if isinstance(value, str):
        return re.sub(r"\{\$handgriff:(\d+)\}", lambda m: _place(int(m.group(1)), results), value)
    return value


def fill_known(value: Any, results: dict[int, int]) -> Any:
    """Wie ``fill`` – aber nur, was schon bekannt ist; ein offener Platzhalter bleibt stehen
    (zum Zeigen: der Entwurf eines Vorschlags, der noch wartet)."""
    if isinstance(value, dict):
        if set(value) == {"$handgriff"}:
            return results.get(int(value["$handgriff"]), value)
        return {k: fill_known(v, results) for k, v in value.items()}
    if isinstance(value, list):
        return [fill_known(v, results) for v in value]
    return value


def _place(ref: int, results: dict[int, int]) -> str:
    if ref not in results:
        raise Waiting(ref)
    return str(results[ref])


#: So lange wartet ein Handgriff höchstens auf eine Sperre – danach ist es ein klarer 409, nie ein
#: Hängen (die Anfrage, die ihn startet, wartet auf ihn).
LOCK_TIMEOUT = "8s"


def _busy(detail: str) -> bool:
    return "lock timeout" in detail.lower() or "LockNotAvailable" in detail


def call(person_id: int, steps: list[Step], *, probe: bool, results: Optional[dict[int, int]] = None,
         done: Optional[Callable[[Session, Any], None]] = None, once: Optional[int] = None) -> Outcome:
    """►►► **Handlungen aufrufen – als diese Person, in eigener Sitzung, der Reihe nach.** ◄◄◄

    ``probe``: danach wird alles verworfen. Sonst wird gespeichert – zusammen mit ``done``
    (``handgriff.done``), oder gar nicht. Was ein Schritt anlegt, setzen die folgenden für
    ``{"$handgriff": ref}`` ein. Die Antwort ist die des letzten Schritts – scheitert einer
    davor, seine. Nur Handlungen aus ``operations``. ``once`` = der Handgriff, der genau einmal
    läuft: seine Sperre wird vor dem ersten Schritt genommen und «schon ausgeführt?» danach
    geprüft – ein zweiter Klick wartet und läuft dann nicht mehr (auch nichts nach aussen)."""
    from ..core.auth import ACTING
    for st in steps:
        if operation_for(st.method, st.path) is None:
            return Outcome(400, detail=f"«{st.method} {st.path}» ist keine Handlung des ERP.")
    db = SessionLocal()
    person = db.query(UserProfile).filter(UserProfile.id == person_id).first()
    if person is None:
        db.close()
        return Outcome(404, detail="Diese Person gibt es nicht.")
    act(db, "person", person.object_id, "handgriff")
    db.execute(text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
    tokens = (AMBIENT.set(db), ACTING.set(person))
    known = dict(results or {})
    try:
        if once is not None and _taken(db, once):
            db.rollback()
            return Outcome(409, detail=f"Handgriff «{once}» ist nicht mehr offen.")
        out = Outcome(400, detail="Nichts zu tun.")
        for st in steps:
            try:
                path, body = fill(st.path, known), fill(st.body, known)
            except Waiting as w:
                db.rollback()
                return Outcome(409, detail=(f"Vorschlag {w.args[0]} legt keine Nummer an – ein "
                                              f"Platzhalter kann nicht auf ihn zeigen; er wartet nur "
                                              f"auf ihn (`wartet_auf`)."))
            if probe:
                with outside.probe():
                    res = _request(st.method, path, body)
            else:
                res = _request(st.method, path, body)
            out = _outcome(res)
            if out.status >= 500 and _busy(out.detail):
                out = Outcome(409, detail="Der Datensatz ist gerade in Arbeit – bitte gleich noch einmal.")
            if not out.ok:
                break
            if st.ref is not None and result_of(out.data) is not None:
                known[st.ref] = result_of(out.data)
        if probe or not out.ok:
            db.rollback()
            return out
        if done is not None:
            done(db, out.data)
        db.commit()
        return out
    except IntegrityError:
        db.rollback()
        return Outcome(409, detail="Dieser Handgriff ist schon ausgeführt.")
    finally:
        AMBIENT.reset(tokens[0])
        ACTING.reset(tokens[1])
        db.close()


def _taken(db: Session, hid: int) -> bool:
    """Sperre auf diesen Handgriff (bis zum Ende der Transaktion), dann: ist er noch offen?"""
    locks.xact(db, locks.HANDGRIFF, hid)
    return bool(db.execute(text(f"SELECT NOT {OPEN_SQL} FROM (SELECT CAST(:h AS bigint) AS id) h"),
                           {"h": hid}).scalar())


def release(db: Session) -> None:
    """►► **Was die Anfrage bis hier schrieb, ist gespeichert, bevor ein Handgriff läuft.** ◄◄
    Ein Handgriff läuft in eigener Sitzung, während die Anfrage auf ihn wartet; hielte sie noch
    eine Sperre (die Anmeldung schreibt die Person), warteten beide aufeinander. Die eine bewusste
    Ausnahme von «einmal am Ende» – und nur hier."""
    db.commit()


def result_of(data: Any) -> Optional[int]:
    """Die Nummer, die eine Handlung angelegt hat – aus ihrer Antwort (``object_id``)."""
    if isinstance(data, dict):
        oid = data.get("object_id")
        return oid if isinstance(oid, int) else None
    return None


def dumps(body: Any) -> str:
    return json.dumps(body, ensure_ascii=False, sort_keys=True)


# ---------------------------------------------------------------------------
# Der vorbereitete Handgriff – Ereignisse im Log
# ---------------------------------------------------------------------------
#
# ``handgriff``          am Datensatz, den er betrifft: {talk? · mail? · mcp?, method, path, body,
#                        line, depends} – vorbereitet, der Probelauf gelang (oder es fehlen Werte)
# ``handgriff.done``     {handgriff, result?}: ausgeführt – eindeutig je Handgriff
# ``handgriff.dropped``  {handgriff, by}: weggelegt (oder durch einen neuen ersetzt)
#
# Offen ist abgeleitet: ohne ``done`` und ohne ``dropped``.

@dataclass
class Handgriff:
    id: int
    at: Any
    object_id: int
    actor_id: Optional[int]
    payload: dict[str, Any]
    done: Optional[dict[str, Any]] = None
    dropped: bool = False
    #: Die KI selbst hat ihn weggelegt (ersetzt) – für die Person kein Ergebnis.
    replaced: bool = False

    @property
    def talk(self) -> Optional[int]:
        return self.payload.get("talk")

    @property
    def private(self) -> bool:
        """Die Person hat ihn für sich vorbereiten lassen – im «+» oder in ihrem Claude (MCP)."""
        return self.talk is not None or self.payload.get("mcp") is not None

    @property
    def depends(self) -> list[int]:
        return [int(d) for d in self.payload.get("depends") or []]

    @property
    def is_open(self) -> bool:
        return self.done is None and not self.dropped


#: ►► **Offen und privat als SQL** – dieselben Regeln wie ``Handgriff.is_open`` und
#: ``Handgriff.private``, für Abfragen über die Log-Zeile ``h`` eines Handgriffs. ◄◄
OPEN_SQL = """NOT EXISTS (SELECT 1 FROM log x WHERE x.event IN ('handgriff.done', 'handgriff.dropped')
                     AND (x.payload ->> 'handgriff')::bigint = h.id)"""
PRIVATE_SQL = "(h.payload ->> 'talk' IS NOT NULL OR h.payload ->> 'mcp' IS NOT NULL)"
#: ►► **Wo ein Handgriff steht** – am Datensatz, den er betrifft. Zeigt sein Pfad auf einen
#: Datensatz, den ein anderer Vorschlag erst anlegt (``/records/{$handgriff:n}/addresses``), steht
#: er dort, sobald der angelegt ist – vorher dort, wo er vorbereitet wurde. ◄◄
PLACE_SQL = r"""COALESCE((SELECT (p.payload ->> 'result')::bigint FROM log p
                    WHERE p.event = 'handgriff.done' AND p.payload ->> 'result' IS NOT NULL
                      AND p.payload ->> 'handgriff'
                          = substring(h.payload ->> 'path' from '\{\$handgriff:(\d+)\}')
                    LIMIT 1), h.object_id)"""


_LOAD = text(f"""
SELECT h.id, h.at, {PLACE_SQL} AS object_id, h.actor_id, h.payload,
       d.payload AS done,
       (SELECT x.payload ->> 'by' FROM log x WHERE x.event = 'handgriff.dropped'
         AND (x.payload ->> 'handgriff')::bigint = h.id LIMIT 1) AS dropped_by
  FROM log h
  LEFT JOIN log d ON d.event = 'handgriff.done' AND (d.payload ->> 'handgriff')::bigint = h.id
 WHERE h.event = 'handgriff' AND h.id = ANY(:ids)
 ORDER BY h.id""")


def load(db: Session, ids: list[int]) -> list[Handgriff]:
    if not ids:
        return []
    return [Handgriff(r.id, r.at, r.object_id, r.actor_id, r.payload or {}, r.done,
                      r.dropped_by is not None, r.dropped_by == "ai")
            for r in db.execute(_LOAD, {"ids": list(ids)})]


def get(db: Session, hid: int) -> Handgriff:
    found = load(db, [hid])
    if not found:
        raise NotFound(f"Handgriff «{hid}» gibt es nicht.")
    return found[0]


def may(h: Handgriff, viewer: UserProfile) -> bool:
    """►►► **Wer einen Handgriff sieht und entscheidet**: aus einem Gespräch nur, wer es führt
    (und der Admin) – ein Gespräch ist privat, ebenso was ihr Claude vorbereitet (MCP); aus einer
    Mail jedes Personal. ◄◄◄"""
    if not h.private:
        return True
    return policy.may(viewer, "private", h.actor_id)


def assert_may(db: Session, hid: int, viewer: UserProfile) -> Handgriff:
    h = get(db, hid)
    if not may(h, viewer):
        raise NotFound(f"Handgriff «{hid}» gibt es nicht.")
    return h


def _path_target(path: str) -> Optional[int]:
    """Die Objektnummer im Pfad – an ihr handelt die Handlung (``/records/100000123``)."""
    m = re.search(r"/(\d{9})(?:/|$)", path)
    return int(m.group(1)) if m else None


def _body_target(body: Any) -> Optional[int]:
    """Sonst der erste Datensatz in den Werten (``…object_id``, ``about``, ``to``)."""
    if not isinstance(body, dict):
        return None
    for key, value in body.items():
        if key.endswith("object_id") and isinstance(value, int):
            return value
    if isinstance(body.get("party"), int):      # ein Auftrag steht bei seiner Person
        return body["party"]
    for key in ("about", "to"):
        values = body.get(key)
        if isinstance(values, list) and values and isinstance(values[0], int):
            return values[0]
    return None


def target_of(path: str, body: Any, home: int) -> int:
    """►► **Der Datensatz, den ein Handgriff betrifft** – dort steht er im Angehefteten. ◄◄"""
    return _path_target(path) or _body_target(body) or home


#: Ein Platzhalter im Pfad: die Nummer, die ein anderer Vorschlag erst anlegen wird.
_WAITING = re.compile(r"\{\$handgriff:\d+\}")


def route_of(path: str) -> str:
    """►► **Der Pfad, wie ihn die Route erkennt** – ein Platzhalter steht für irgendeine Nummer.
    Die eine Ersetzung für Probelauf und Ansicht: vorher setzte der eine eine Nummer ein und die
    andere nichts, und ein Vorschlag mit Platzhalter hatte in der Ansicht keinen Satz. ◄◄"""
    return _WAITING.sub("100000001", path)


def prepare(db: Session, person: UserProfile, *, method: str, path: str, body: Any, line: str,
            home: int, talk: Optional[int] = None, mcp: Optional[int] = None,
            depends: Optional[list[int]] = None) -> tuple[Optional[int], Outcome]:
    """►►► **Einen Vorschlag vorbereiten** – erst der Probelauf (als ``person``; offene
    Vorschläge, auf die er wartet, laufen davor mit), dann das Ereignis ``handgriff``. Geht er
    nicht, entsteht nichts, und das ``Outcome`` sagt warum (die KI korrigiert). Fehlen nur Werte,
    wird er trotzdem einer, **wenn es eine Maske gibt**, in der die Person sie ergänzt – sonst fragt
    die KI danach. ◄◄◄"""
    op = operation_for(method, route_of(path))
    if op is None:
        return None, Outcome(400, detail=f"«{method} {path}» ist keine Handlung, die ein Vorschlag sein kann.")
    wrong = unknown(op, body)
    if wrong:
        return None, Outcome(422, detail=wrong, code="unknown_field")
    # Worauf er wartet, muss die Person sehen dürfen – sonst gäbe es keine Kette, nur ein Leck.
    mine = [d for d in load(db, [int(x) for x in depends or []]) if may(d, person)]
    deps = [d.id for d in mine]
    # **Die ganze Kette läuft im Probelauf mit** (B43): wartet ein Vorschlag davor selbst auf
    # einen, läuft auch der mit – zuerst der tiefste.
    chain = _chain(db, person, mine)
    before = [d for d in chain if d.is_open]
    known = {d.id: int(d.done.get("result")) for d in chain if d.done and d.done.get("result")}
    steps = [Step(d.payload["method"], d.payload["path"], d.payload.get("body"), d.id)
             for d in before] + [Step(method, path, body)]
    out = Outcome(200) if op.hand else call(person.id, steps, probe=True, results=known)
    # Ging der Probelauf nach aussen (KI, Zahlung), ist er bis dorthin gelungen – der echte Lauf
    # darf es; eine Datei lässt sich nicht probieren (sie kommt mit dem Entwurf). Fehlen nur Werte
    # (400, 422) und gibt es eine Maske, wird er trotzdem ein Vorschlag; was sie nicht darf, nie.
    if not out.ok and not out.hand and not op.hand and not (incomplete(out) and opens(op, body) != "take"):
        return None, out
    target = target_of(path, body, home)
    payload: dict[str, Any] = {
        "method": method, "path": path, "body": body, "line": " ".join(line.split())[:300],
        "depends": deps}
    if incomplete(out):
        payload.update(missing=out.detail, missing_fields=out.fields)
    now = _now(method, path, body, person, db)
    if now is not None:         # wie es war, als er entstand – ``run`` überschreibt nichts Neueres
        payload["seen"] = {k: now[k] for k in body if k in now}
    if talk is not None:
        payload["talk"] = talk
    if mcp is not None:
        payload["mcp"] = mcp
    hid = log.event(db, "handgriff", target, payload, kind="ai", actor=person.object_id)
    return hid, out


def _now(method: str, path: str, body: Any, viewer: UserProfile, db: Session) -> Optional[dict[str, Any]]:
    """►► **Wie der Datensatz jetzt ist, den eine Änderung trifft** – aus der Route, die ihn
    zeigt, oder ``None``. ◄◄ Hat die Zeile keine eigene (eine Anschrift, eine Position), steht sie in
    einer Liste ihres Datensatzes; die Angaben des Belegs zeigt sein Geld."""
    if method not in ("PATCH", "PUT") or not isinstance(body, dict) or _WAITING.search(path):
        return None
    head, _, last = path.rpartition("/")
    places = [path, head] + ([re.sub(r"/lines$", "/money", head), head.rpartition("/")[0]] if last.isdigit() else [])
    for place in dict.fromkeys(places):
        if operation_for("GET", place, reads()) is None:
            continue
        data = look(place, viewer=viewer, db=db).data
        if not isinstance(data, dict):
            continue
        if place != path and last.isdigit():
            data = next((x for v in data.values() if isinstance(v, list) for x in v
                         if isinstance(x, dict) and x.get("id") == int(last)), None)
        if data is not None and any(k in data for k in body):
            return data
    return None


def current(h: Handgriff, viewer: UserProfile, db: Session) -> Optional[dict[str, Any]]:
    """Wie der Datensatz jetzt ist, den dieser Vorschlag ändert (``None``: er ändert keinen)."""
    return _now(h.payload.get("method") or "", h.payload.get("path") or "", h.payload.get("body"), viewer, db)


def _stale(h: Handgriff, viewer: UserProfile, db: Session) -> None:
    """Was sich an den betroffenen Feldern seit dem Vorschlag geändert hat – dann weist «Übernehmen» ab."""
    seen, body = h.payload.get("seen"), h.payload.get("body")
    if not seen:
        return
    now = current(h, viewer, db) or {}
    changed = [k for k, v in seen.items() if k in now and dumps(now[k]) != dumps(v)
               and dumps(now[k]) != dumps(body.get(k))]
    if not changed:
        return
    from .proposal_view import word
    op = operation_for(h.payload["method"], h.payload["path"])
    raise Conflict(f"Inzwischen geändert: {', '.join(word(op, k) for k in changed)}. Bitte die Karte neu ansehen "
            f"und den Vorschlag weglegen oder neu vorbereiten lassen.",
                   code="stale", field=changed[0])


def _chain(db: Session, person: UserProfile, first: list[Handgriff],
           depth: int = 8) -> list[Handgriff]:
    """Die Vorschläge, auf die ``first`` wartet, **mit allem, worauf diese warten** – in der
    Reihenfolge, in der sie laufen müssen (das Tiefste zuerst), jeder einmal."""
    out: list[Handgriff] = []
    seen: set[int] = set()

    def visit(items: list[Handgriff], level: int) -> None:
        for d in items:
            if d.id in seen or level > depth:
                continue
            seen.add(d.id)
            below = [x for x in load(db, d.depends) if may(x, person)] if d.is_open else []
            visit(below, level + 1)
            out.append(d)
    visit(first, 0)
    return out


def incomplete(out: Outcome) -> bool:
    """►► **Es fehlen nur Werte** – die Route wies die Werte ab (400, 422), nicht die Person oder
    die Sache. Das ergänzt die Person; alles andere (Rechte, unbekannt, gesperrt) nie – auch kein
    Feld, das es an der Handlung gar nicht gibt (``unknown_field``): der Entwurf hätte keinen Platz
    dafür und liesse es still fallen (Testlauf 29.11.2026, B14). ◄◄"""
    return out.status in (400, 422) and not out.hand and out.code != "unknown_field"


def _results(db: Session, deps: list[int]) -> tuple[dict[int, int], list[int]]:
    """Die Nummern der Handgriffe, auf die einer wartet – und auf welche er noch wartet: jeden,
    der **nicht übernommen** ist (offen oder weggelegt). Übernommen ist übernommen, auch ohne
    Nummer: eine Handlung, die nichts anlegt (ein Stempel, eine Änderung), gibt keine – wer nach
    ihr kommt, wartete sonst für immer (Befund 16.12.2026: Pause als Kette von Stempeln). Ein
    Platzhalter auf einen Vorschlag ohne Nummer bleibt nie still leer: ``fill`` weist ab."""
    known, waiting = {}, []
    for d in load(db, deps):
        if d.done is None:
            waiting.append(d.id)
        elif d.done.get("result"):
            known[d.id] = int(d.done["result"])
    return known, waiting


def _waits_text(db: Session, waiting: list[int]) -> str:
    """Der Satz, worauf ein Vorschlag wartet – ein weggelegter wird nie mehr angelegt."""
    gone = [d.id for d in load(db, waiting) if not d.is_open]
    if gone:
        return (f"Wartet auf Vorschlag {', '.join(map(str, gone))} – der ist weggelegt. Diesen "
                f"Vorschlag weglegen und neu vorbereiten lassen.")
    return f"Wartet auf Vorschlag {', '.join(map(str, waiting))}."


def waiting_on(db: Session, hid: int) -> list[int]:
    """Die offenen Vorschläge, die auf diesen warten (``depends``) – auch über mehrere Stufen."""
    out: list[int] = []
    todo = [hid]
    while todo:
        rows = db.execute(text(f"""
            SELECT h.id FROM log h WHERE h.event = 'handgriff' AND {OPEN_SQL}
               AND h.payload -> 'depends' @> CAST(:d AS jsonb) ORDER BY h.id"""),
            {"d": json.dumps([todo.pop()])}).scalars().all()
        for r in rows:
            if r not in out:
                out.append(r)
                todo.append(r)
    return out


def run(db: Session, viewer: UserProfile, hid: int) -> tuple[Handgriff, Outcome]:
    """►►► **Übernehmen – am Datensatz, genau einmal, ganz oder gar nicht.** ◄◄◄ Die Person hat den
    Vorschlag dort geöffnet, wo er wirkt, und sieht, was er ändert (``changes``: alt → neu, wie es
    jetzt ist). Als ``viewer`` (seine Rechte), durch die echte Route. Abgewiesen wird, was nicht
    offen ist und worauf er noch wartet; was die Route abweist, sagt ihr Satz."""
    h = assert_may(db, hid, viewer)
    if h.payload.get("mail") is not None:
        raise Conflict("Vorschläge aus Mails gibt es nicht mehr – bitte von Hand eintragen.")
    if not h.is_open:
        raise Conflict(f"Vorschlag «{hid}» ist schon "
                       f"{'übernommen' if h.done else 'weggelegt'}.")
    known, waiting = _results(db, h.depends)
    if waiting:
        raise Conflict(_waits_text(db, waiting))
    op = operation_for(h.payload["method"], h.payload["path"])
    where = opens(op, h.payload.get("body"))
    if op is not None and (op.in_draft or where == "form" or op.key == _MESSAGES and where == "draft"):
        # Befund 06.12.2026: ein verfasster Vertrag «übernommen» – die Route speichert nichts, es
        # entstand nichts und niemand sagte es. Er entsteht im Entwurf, mit «Freigeben».
        # Ebenso, was hinausgeht oder ein Papier stellt: der Mensch sieht es, bevor es geschieht.
        raise Conflict(f"Vorschlag «{hid}» entsteht im Entwurf – öffnen und dort freigeben.", code="in_draft")
    _stale(h, viewer, db)

    def done(s: Session, data: Any) -> None:
        log.event(s, "handgriff.done", h.object_id, {"handgriff": h.id, "result": result_of(data)})
    step = Step(h.payload["method"], h.payload["path"], h.payload.get("body"))
    release(db)
    out = call(viewer.id, [step], probe=False, results=known, done=done, once=h.id)
    db.expire_all()
    if not out.ok:      # die KI liest im Gespräch, woran es lag
        log.event(db, "handgriff.failed", h.object_id, {"handgriff": h.id, "detail": out.detail})
        release(db)         # die Abweisung selbst nimmt sonst alles zurück
    return get(db, hid), out


def drop_from_mail(db: Session) -> int:
    """**Offene Vorschläge aus Mails weglegen** – sie entstanden mit den Rechten dessen, dem das
    Postfach gehört, aus dem Text eines Fremden, und standen für jedes Personal da (Inhaber
    22.12.2026: aus). Läuft im Takt; danach gibt es keine mehr."""
    rows = db.execute(text(f"SELECT h.id, h.object_id FROM log h WHERE h.event = 'handgriff' "
                           f"AND h.payload ->> 'mail' IS NOT NULL AND {OPEN_SQL}")).all()
    for r in rows:
        log.event(db, "handgriff.dropped", r.object_id, {"handgriff": r.id, "by": "system"})
    return len(rows)


def drop(db: Session, viewer: UserProfile, hid: int, by: str = "person") -> Handgriff:
    """**Weg** – der Handgriff geschieht nicht. Zweimal ist einmal; ausgeführt ist ausgeführt.
    **Was auf ihn wartet, geht mit** (``waiting_on``): eine Person, deren Firma nie angelegt wird,
    hätte sonst einen Platzhalter ohne Nummer – die KI bereitet sie neu vor, auf den neuen
    Vorschlag."""
    assert_may(db, hid, viewer)
    for dep in waiting_on(db, hid):
        if may(get(db, dep), viewer):
            _drop_one(db, viewer, dep, by)
    return _drop_one(db, viewer, hid, by)


def also_text(also: list[int]) -> str:
    """Für die KI: was mit weggelegt wurde – sie bereitet es neu vor, auf den neuen Vorschlag."""
    if not also:
        return ""
    return (f" Mit ihm weggelegt, weil sie darauf warteten: {', '.join(map(str, also))} – neu "
            f"vorbereiten, mit `wartet_auf` auf den neuen Vorschlag.")


def _drop_one(db: Session, viewer: UserProfile, hid: int, by: str) -> Handgriff:
    # Dieselbe Sperre wie «Übernehmen» (``_taken``): sonst könnten beide zugleich gelingen.
    locks.xact(db, locks.HANDGRIFF, hid)
    h = get(db, hid)
    if h.done is not None:
        raise Conflict(f"Handgriff «{hid}» ist schon ausgeführt.")
    if not h.dropped:
        log.event(db, "handgriff.dropped", h.object_id, {"handgriff": h.id, "by": by},
                  kind="ai" if by == "ai" else None, actor=viewer.object_id if by == "ai" else None)
    db.flush()
    return get(db, hid)


def settle(db: Session, viewer: UserProfile, hid: int, result: Optional[int]) -> Handgriff:
    """**Im Entwurf erledigt** – die Person hat den Vorschlag in seinem Entwurf geöffnet und dort
    freigegeben (Person, Firma, Artikel, Auftrag, Dokument). ``result`` = was dabei entstand."""
    assert_may(db, hid, viewer)
    # Dieselbe Sperre wie «Übernehmen» und «Weg»: zwei Fenster, die zugleich freigeben, ergeben
    # einmal «erledigt» und einmal einen klaren Satz – nie zwei Einträge oder einen Absturz.
    locks.xact(db, locks.HANDGRIFF, hid)
    h = get(db, hid)
    if not h.is_open:
        raise Conflict(f"Handgriff «{hid}» ist nicht mehr offen.")
    # Wie «Übernehmen»: was auf einen anderen Vorschlag wartet, ist erst nach ihm erledigt.
    _known, waiting = _results(db, h.depends)
    if waiting:
        raise Conflict(_waits_text(db, waiting))
    log.event(db, "handgriff.done", h.object_id, {"handgriff": h.id, "result": result,
                                                 "draft": True})
    db.flush()
    return get(db, hid)


_OPEN_AT = text(f"""
SELECT h.id FROM log h
 WHERE h.event = 'handgriff' AND {PLACE_SQL} = :o
   AND (NOT {PRIVATE_SQL} OR h.actor_id = :me)
   AND {OPEN_SQL}
 ORDER BY h.id""")


def open_at(db: Session, object_id: int, viewer: UserProfile) -> list[Any]:
    """►►► **Die offenen Handgriffe an einem Datensatz** – nur die
    eigenen (ein Gespräch ist privat; alte aus Mails legt der Takt weg). ◄◄◄"""
    from .proposal_view import view
    ids = [r.id for r in db.execute(_OPEN_AT, {"o": object_id, "me": viewer.object_id or 0})]
    return view(db, load(db, ids), viewer)


_OPEN_WHERE = text(f"""
SELECT {PLACE_SQL} AS object_id, CASE WHEN {PRIVATE_SQL} THEN h.actor_id END AS only,
       min(h.at) AS since FROM log h
 WHERE h.event = 'handgriff'
   AND (h.payload ->> 'mail' IS NOT NULL OR ({PRIVATE_SQL} AND h.actor_id IS NOT NULL))
   AND {OPEN_SQL}
 GROUP BY 1, 2""")


def open_where(db: Session) -> list[Any]:
    """►► **Wo offene Vorschläge stehen** – je Datensatz (``object_id``) und, bei privaten, je
    Person (``only``; ``None`` nur bei alten aus Mails), mit dem ältesten (``since``). Sie
    zählen dort in «zu tun» (EINE Abfrage). ◄◄"""
    return list(db.execute(_OPEN_WHERE))
