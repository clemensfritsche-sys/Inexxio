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
import os
import re
from contextlib import nullcontext
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Optional

import httpx
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from ..core import locks, outside
from ..core.actor import act
from ..core.database import AMBIENT, SessionLocal
from ..models import StaffFact, UserProfile
from . import log, objects, viewers as lock
from ..domain.errors import Conflict, Invalid, NotFound
from ..domain import article as art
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

    #: Privat (``policy.PRIVATE_ROUTE`` an der Route): nur die Person und der Admin sehen es.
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
    #: Im Probelauf: ein Wert ist da, aber falsch (``_wrong``) – daraus wird nie ein Vorschlag.
    wrong: bool = False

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


#: ►► **Die Zahlen der Bücher** – Bank, MWST, Bilanz, Jahresabschluss, Kosten und Ergebnis, Kurse: nur der Admin sieht
#:    sie, und seine KI für ihn (Inhaber, 23.12.2026). **Nicht der Lohnlauf** (``routers.pay``); in Bank und Büchern
#:    steht der Lohn als eine Zeile, eine von Hand überwiesene Zahlung mit dem Namen aus dem Kontoauszug. ◄◄
BOOKS = ("routers.bank", "routers.ledger", "routers.vat", "routers.year", "routers.planning", "routers.money")


def _books(route: Any, op: dict[str, Any]) -> bool:
    """Eine Zahl der Bücher, die man lesen kann – keine Datei zum Herunterladen."""
    answer = ((op.get("responses") or {}).get("200") or {}).get("content") or {}
    return route.endpoint.__module__.endswith(BOOKS) and bool((answer.get("application/json") or {}).get("schema"))


#: Der Bauplan der Schnittstelle, wie er mit dem Code eingecheckt ist (die CI hält ihn aktuell).
SPEC = Path(__file__).resolve().parents[2] / "openapi.json"


def _spec(app: Any) -> dict[str, Any]:
    """**Im Dienst gelesen statt gerechnet**: das Rechnen kostet nach jedem Start einmal zwei bis drei Sekunden, und solange
    steht alles andere. Lokal und im Test gilt der Code (``K_SERVICE`` setzt nur Cloud Run)."""
    if os.environ.get("K_SERVICE"):
        return json.loads(SPEC.read_text(encoding="utf-8"))
    return app.openapi()


@lru_cache(maxsize=2)
def _routes(reading: bool) -> tuple[Operation, ...]:
    """Die Routen des Personals – schreibende (``reading=False``) oder lesende (``GET``)."""
    from fastapi.routing import APIRoute, iter_route_contexts

    from ..core.auth import get_current_user, require_admin, require_employee
    from ..main import app
    spec = _spec(app)
    found: list[Operation] = []
    for c in iter_route_contexts(app.routes):
        route = c.route
        methods = set(c.methods or ()) - {"HEAD"}
        if not isinstance(route, APIRoute) or not methods or (methods <= {"GET"}) != reading:
            continue
        # Das Gespräch selbst, die Anmeldung von Claude, der Zugang einer Person (Passkeys,
        # Verbindungen) und Onshape (ein fremder Dienst, gelesen beim Wählen eines
        # Teils am Artikel; «Nummer nach Onshape» an einer Fassung geht nach
        # aussen und lässt sich nicht proben) sind keine Handlungen der KI; «Übrige Mails» liest nur die Person.
        if route.endpoint.__module__.endswith(("routers.assistant", "routers.mcp", "routers.access",
                                               "routers.passkey", "routers.onshape",
                                               "routers.dictation", "routers.mail_rest")) \
                or c.path.endswith("/onshape"):
            continue
        # Was eine Maschine ist, ob ihre Unterlagen stimmen und die Erklärung selbst: das sagt ein Mensch.
        if not reading and "/conformity" in c.path:
            continue
        # Welches Konto bei einem Anbieter gemeint ist und was darin steht, kann die Karte nicht zeigen: berichtigt
        # und entfernt wird es von Hand (Eintragen darf ein Vorschlag sein).
        if not reading and c.path.endswith("/logins/{login_id}"):
            continue
        calls = _calls(route.dependant)
        # Lesen darf die KI, was jedes Personal darf, dazu die Zahlen der Bücher (``BOOKS``) – sie liest
        # als die Person, einem anderen als dem Admin sagt die Route nein. Eine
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
        method = sorted(methods)[0]
        op = spec["paths"].get(c.path, {}).get(method.lower(), {})
        books = reading and _books(route, op)
        if not staff and (not books if reading else require_admin not in calls):
            continue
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
#: zurück (der Dialog trägt den Schlüssel, der es genau einmal macht); das 3D-Modell der Website (gerechnet und angesehen im ERP);
#: «Kunde informiert» (das sagt, wer mit ihm sprach) und «Rückruf aufheben».
_BY_HAND = ("/preview", "/connect", "/card-refunds", "/sale/model", "/informed", "/informed/undo", "/clear")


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


def _goes_out(op: Operation, body: Any) -> bool:
    """Eine E-Mail – sie geht nur aus der Eingabe hinaus; ein Kanal, den es nicht gibt, gilt als solche."""
    channel = str(body.get("channel") or "") if isinstance(body, dict) else ""
    return op.key == _MESSAGES and channel not in dc.CHANNELS


def opens(op: Optional[Operation], body: Any) -> str:
    """►►► **Wo ein Vorschlag entschieden wird** – EINE Regel für Karte und «Übernehmen». ◄◄◄
    ``take``: die Karte zeigt alles (``_shows_all``), «Übernehmen» führt aus. ``draft``: die Maske bzw. die Eingabe
    öffnet ausgefüllt. ``form``: das Formular mit Vorschau am Datensatz."""
    if op is None:
        return "take"
    if op.key == _MESSAGES or op.key in _MASKS:     # jede Nachricht, auch Notiz und Anruf (U125): lesen, ändern, speichern
        return "draft"
    return "form" if op.form or not _shows_all(op) else "take"


def operations() -> tuple[Operation, ...]:
    """►►► **Alle Handlungen, die ein Handgriff sein können** – abgeleitet, nie gepflegt: sie
    schreiben, verlangen Personal und nehmen JSON (mit Datei: nur von Hand). ◄◄◄"""
    return _routes(False)


def reads() -> tuple[Operation, ...]:
    """►►► **Alles, was das ERP jedem Personal zeigt** – die lesenden Routen (``GET``), die die KI
    mit ``look`` abruft –, dazu für den Admin die Zahlen der Bücher (``BOOKS``). Abgeleitet wie ``operations``. ◄◄◄"""
    return _routes(True)


def _resolve(schema: Any, spec: dict[str, Any], depth: int = 0) -> Any:
    """``$ref`` aufgelöst – die Felder einer Handlung stehen an einer Stelle."""
    if depth > 6:
        return {}
    if isinstance(schema, dict):
        if "$ref" in schema:
            name = schema["$ref"].rsplit("/", 1)[-1]
            return _resolve(spec["components"]["schemas"].get(name, {}), spec, depth + 1)
        # Was nur ein Mensch nennt (``schemas/common.BY_HUMAN``), sieht die KI nicht – vorgeschlagen ist es unbekannt.
        return {k: _resolve({n: f for n, f in v.items() if not (isinstance(f, dict) and f.get("x-by-human"))}
                            if k == "properties" and isinstance(v, dict) else v, spec, depth) for k, v in schema.items()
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
    """Der Pfad einer Handlung als Muster – ein Platzhalter steht für einen Teil."""
    return "^" + re.sub(r"\{[^}]+\}", "[^/]+", o.path) + "$"


def path_values(o: Operation, path: str) -> list[tuple[str, str]]:
    """Was in diesem Aufruf für jeden Platzhalter des Pfads steht."""
    found = re.match(re.sub(r"\{[^}]+\}", "([^/]+)", o.path) + "$", path)
    return list(zip(re.findall(r"{(\w+)}", o.path), found.groups())) if found else []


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

#: ►► **Was an einer bestehenden Person oder Firma nur ein Mensch ändert** – wer was darf, und wohin Geld geht
#: (auch das Lohnkonto, eine Angabe der Art «iban»). ◄◄ Beim Anlegen darf es dabei sein: dort öffnet die Maske.
_BY_PERSON = ("role", "iban")
BY_PERSON_SAID = "Rolle und Kontonummer ändert ein Mensch direkt am Datensatz."


def by_person(db: Session, op: Operation, path: str, body: Any) -> Optional[str]:
    """Das Feld, das ein Vorschlag an einem bestehenden Datensatz nicht ändert – verschachtelt gesucht, oder ``None``.
    Auch das Bestätigen eines gemeldeten Lohnkontos ist eine solche Änderung."""
    if "{object_id}" not in op.path:
        return None
    if op.path.endswith("/staff-facts/{fact_id}/confirm"):
        nr = path.rstrip("/").split("/")[-2]
        fact = db.get(StaffFact, int(nr)) if nr.isdigit() else None
        return "kind" if fact is not None and fact.kind in _BY_PERSON else None
    return _by_person_in(body)


def _by_person_in(value: Any) -> Optional[str]:
    value = unpacked(value)
    if isinstance(value, list):
        return next((hit for v in value if (hit := _by_person_in(v))), None)
    if not isinstance(value, dict):
        return None
    if value.get("kind") in _BY_PERSON:
        return "kind"
    # Die Rolle einer DATEI (Zeichnung, Zuschnitt …) ist keine Rolle einer Person – nur mit Dokument und bekanntem Wort.
    of_file = "doc" in value and value.get("role") in tuple(art.ROLES)
    return next((hit for k, v in value.items() if not (of_file and k == "role")
                 if (hit := k if k in _BY_PERSON else _by_person_in(v))), None)


def _request(method: str, path: str, body: Any, params: Optional[dict[str, Any]] = None,
             file: Optional[tuple[str, bytes, str]] = None, form: bool = False) -> httpx.Response:
    """Die Route über ASGI aufrufen – in einer eigenen Ereignisschleife dieses Threads; der
    Kontext (Sitzung, Person, Probelauf) reist mit. ``form``: eine Route mit Datei nimmt eine Form statt JSON."""
    from ..main import app

    async def go() -> httpx.Response:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://handgriff") as c:
            sent = {"json": body} if not form else {
                "data": {k: v if isinstance(v, str) else dumps(v) for k, v in (body or {}).items() if v is not None},
                "files": {"files": file} if file else None}
            return await c.request(method, path, params=params or None, **sent)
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


#: So lange wartet ein Handgriff höchstens auf eine Sperre – danach ist es ein klarer 409, nie ein
#: Hängen (die Anfrage, die ihn startet, wartet auf ihn).
LOCK_TIMEOUT = "8s"


def _busy(detail: str) -> bool:
    return "lock timeout" in detail.lower() or "LockNotAvailable" in detail


def call(person_id: int, method: str, path: str, body: Any = None, *, probe: bool,
         done: Optional[Callable[[Session, Any], None]] = None, once: Optional["Handgriff"] = None) -> Outcome:
    """►►► **Eine Handlung aufrufen – als diese Person, in eigener Sitzung.** ◄◄◄

    ``probe``: danach wird alles verworfen. Sonst wird gespeichert – zusammen mit ``done``
    (``handgriff.done``), oder gar nicht. Nur Handlungen aus ``operations``. ``once`` = der Vorschlag, der
    genau einmal läuft: seine Sperre wird vor dem Aufruf genommen und «schon ausgeführt?» danach
    geprüft – ein zweiter Klick wartet und läuft dann nicht mehr (auch nichts nach aussen)."""
    from ..core.auth import ACTING
    op = operation_for(method, path)
    if op is None:
        return Outcome(400, detail=f"«{method} {path}» ist keine Handlung des ERP.")
    db = SessionLocal()
    if (at := by_person(db, op, path, body)) is not None:     # im Probelauf und beim Übernehmen
        db.close()
        return Outcome(403, detail=BY_PERSON_SAID, code="by_person", fields={at: BY_PERSON_SAID})
    person = db.query(UserProfile).filter(UserProfile.id == person_id).first()
    if person is None:
        db.close()
        return Outcome(404, detail="Diese Person gibt es nicht.")
    act(db, "person", person.object_id, "handgriff")
    db.execute(text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
    tokens = (AMBIENT.set(db), ACTING.set(person))
    try:
        if once is not None and _taken(db, once):
            db.rollback()
            return Outcome(409, detail=f"Vorschlag «{once.id}» ist nicht mehr offen oder wurde eben geändert.", code="stale")
        file, values = _file_of(db, body) if op.hand else (None, body)
        with outside.probe() if probe else nullcontext():
            out = _outcome(_request(method, path, values, file=file, form=op.hand))
        if op.hand and "files" in out.fields:       # im Vorschlag heisst das Feld ``file``
            out = replace(out, detail="Es fehlt die Datei (`file`: ihr Schlüssel).",
                          fields={("file" if k == "files" else k): v for k, v in out.fields.items()})
        if out.status >= 500 and _busy(out.detail):
            out = Outcome(409, detail="Der Datensatz ist gerade in Arbeit – bitte gleich noch einmal.")
        if probe or not out.ok:
            db.rollback()
            return out
        if done is not None:
            done(db, out.data)
        db.commit()
        return out
    except NotFound as exc:                     # die Datei zum Vorschlag (``_file_of``)
        db.rollback()
        return Outcome(422, detail=exc.detail, fields={"file": exc.detail})
    except IntegrityError:
        db.rollback()
        return Outcome(409, detail="Dieser Vorschlag ist schon ausgeführt.")
    except OperationalError as exc:             # eine Sperre, auf die niemand länger wartet
        db.rollback()
        if not _busy(str(exc)):
            raise
        return Outcome(409, detail="Der Vorschlag ist gerade in Arbeit – bitte gleich noch einmal.")
    finally:
        AMBIENT.reset(tokens[0])
        ACTING.reset(tokens[1])
        db.close()


def _file_of(db: Session, body: Any) -> tuple[Optional[tuple[str, bytes, str]], dict[str, Any]]:
    """Die Datei eines Vorschlags über ihren Schlüssel (``file``) – und die übrigen Werte. Ohne Schlüssel keine Datei:
    das sagt die Route. Ein Schlüssel, den es nicht gibt, ist ein Fehler der KI, kein fehlender Wert."""
    from . import attachments, documents
    values = dict(body) if isinstance(body, dict) else {}
    key = values.pop("file", None)
    if not key:
        return None, values
    try:
        att = documents.basket_file(db, str(key))
        return (att.filename or "datei", attachments.bytes_of(att), att.mime), values
    except NotFound as exc:
        raise NotFound(f"Die Datei «{key}» gibt es nicht. Nimm den Schlüssel genau so, wie er beim Hochladen kam, "
                       "oder lade sie neu hoch.") from exc


def _taken(db: Session, h: "Handgriff") -> bool:
    """Sperre auf diesen Vorschlag (bis zum Ende der Transaktion), dann: ist er noch offen, in dieser Fassung?"""
    locks.xact(db, locks.HANDGRIFF, h.id)
    return bool(db.execute(text(
        f"SELECT NOT ({OPEN_SQL}) OR :rev <> coalesce((SELECT max(x.id) FROM log x WHERE x.event = 'handgriff.changed' "
        "AND (x.payload ->> 'handgriff')::bigint = h.id), 0) FROM (SELECT CAST(:h AS bigint) AS id) h"),
        {"h": h.id, "rev": h.rev}).scalar())


#: Anlegen, wofür der Feed eine Maske hat – ihr Wort in der Adresse (``use-url-params``, `?neu=…`).
_NEW = {"/api/v1/erp/records": "person", "/api/v1/admin/companies": "company", "/api/v1/erp/templates": "template",
        "/api/v1/erp/orders": "order", "/api/v1/erp/articles": "article", "/api/v1/erp/documents": "document",
        "/api/v1/erp/documents/compose": "document"}


def link(h: Handgriff) -> str:
    """Wo die Person ihn öffnet: die ausgefüllte Maske, sonst der Datensatz, an dem er steht."""
    new = _NEW.get(h.payload.get("path") or "") if h.payload.get("method") == "POST" else None
    return f"/erp?neu={new}&handgriff={h.id}" if new else f"/erp?open={h.object_id}"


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
# ``handgriff``          am Datensatz, den er betrifft: {talk · mcp · oder message, method, path, body,
#                        line} – vorbereitet, der Probelauf gelang (oder es fehlen Werte)
# ``handgriff.changed``  {handgriff, body, line, …}: neu gefasst – dieselbe Nummer, die jüngste Fassung gilt
# ``handgriff.done``     {handgriff, result?}: ausgeführt – eindeutig je Handgriff
# ``handgriff.dropped``  {handgriff, by}: weggelegt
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
    #: Die KI selbst hat ihn weggelegt – für die Person kein Ergebnis.
    withdrawn: bool = False
    #: Welche Fassung gilt (die Log-Id der jüngsten Änderung, 0 = die erste) – übernommen wird nur, was jemand sah.
    rev: int = 0
    #: Aus einer Mail (``sender_read``): ihre Personen und ihr Schloss (``None``, ``None`` = alle) – ``gone``, wenn es sie nicht mehr gibt.
    personal: Optional[list[int]] = None
    viewers: Optional[list[int]] = None
    gone: bool = False

    @property
    def message(self) -> Optional[int]:
        """Die Mail, aus der er kam. (Der erste Anlauf schrieb ``mail``: jene Vorschläge bleiben verborgen.)"""
        return self.payload.get("message")

    @property
    def talk(self) -> Optional[int]:
        return self.payload.get("talk")

    @property
    def private(self) -> bool:
        """Die Person hat ihn für sich vorbereiten lassen – im «+» oder in ihrem Claude (MCP)."""
        return self.talk is not None or self.payload.get("mcp") is not None

    @property
    def is_open(self) -> bool:
        return self.done is None and not self.dropped


#: ►► **Offen und privat als SQL** – dieselben Regeln wie ``Handgriff.is_open`` und
#: ``Handgriff.private``, für Abfragen über die Log-Zeile ``h`` eines Handgriffs. ◄◄
#: Je Ereignis EIN ``NOT EXISTS`` mit der Nummer als Zahl: nur so greifen ``ix_log_handgriff_done`` und
#: ``…_dropped`` (Wächter ``test_vorschlag_wahr``) – sonst wächst jedes Öffnen mit der Zahl aller Vorschläge.
OPEN_SQL = """NOT EXISTS (SELECT 1 FROM log x WHERE x.event = 'handgriff.done'
                     AND (x.payload ->> 'handgriff')::bigint = h.id)
         AND NOT EXISTS (SELECT 1 FROM log y WHERE y.event = 'handgriff.dropped'
                     AND (y.payload ->> 'handgriff')::bigint = h.id)"""
#: Aus einer Mail: ihn sieht, wer sie sieht (``viewers.sql`` für ``m``).
_FROM_MAIL_SQL = """EXISTS (SELECT 1 FROM messages m WHERE m.id = (h.payload ->> 'message')::bigint AND m.is_active AND {sees})"""
PRIVATE_SQL = "(h.payload ->> 'talk' IS NOT NULL OR h.payload ->> 'mcp' IS NOT NULL)"
#: Die jüngste Fassung eines Vorschlags liegt über der ersten (``ix_log_handgriff_changed``).
_LOAD = text("""
SELECT h.id, h.at, coalesce(c.object_id, h.object_id) AS object_id, h.actor_id, h.payload || coalesce(c.payload - 'handgriff', '{}'::jsonb) AS payload,
       d.payload AS done, coalesce(c.id, 0) AS rev,
       (SELECT x.payload ->> 'by' FROM log x WHERE x.event = 'handgriff.dropped'
         AND (x.payload ->> 'handgriff')::bigint = h.id LIMIT 1) AS dropped_by,
       m.personal, m.viewers, m.is_active IS NOT TRUE AS gone
  FROM log h
  LEFT JOIN messages m ON m.id = (h.payload ->> 'message')::bigint
  LEFT JOIN log d ON d.event = 'handgriff.done' AND (d.payload ->> 'handgriff')::bigint = h.id
  LEFT JOIN LATERAL (SELECT x.id, x.object_id, x.payload FROM log x WHERE x.event = 'handgriff.changed'
                        AND (x.payload ->> 'handgriff')::bigint = h.id ORDER BY x.id DESC LIMIT 1) c ON true
 WHERE h.event = 'handgriff' AND h.id = ANY(:ids)
 ORDER BY h.id""")


def load(db: Session, ids: list[int]) -> list[Handgriff]:
    if not ids:
        return []
    return [Handgriff(r.id, r.at, r.object_id, r.actor_id, r.payload or {}, r.done,
                      r.dropped_by is not None, r.dropped_by == "ai", r.rev, r.personal, r.viewers, r.gone)
            for r in db.execute(_LOAD, {"ids": list(ids)})]


def get(db: Session, hid: int) -> Handgriff:
    found = load(db, [hid])
    if not found:
        raise NotFound(f"Den Vorschlag «{hid}» gibt es nicht.")
    return found[0]


def may(h: Handgriff, viewer: UserProfile) -> bool:
    """►►► **Wer einen Handgriff sieht und entscheidet**: aus einem Gespräch nur, wer es führt
    (und der Admin) – ein Gespräch ist privat, ebenso was ihr Claude vorbereitet (MCP); aus einer
    Mail genau, wer die Mail sieht. Einen anderen Vorschlag gibt es nicht. ◄◄◄"""
    if h.message is not None:
        return not h.gone and policy.is_staff(viewer) and lock.sees_message(viewer, h)
    return h.private and policy.may(viewer, "private", h.actor_id)


def assert_may(db: Session, hid: int, viewer: UserProfile) -> Handgriff:
    h = get(db, hid)
    if not may(h, viewer):
        raise NotFound(f"Den Vorschlag «{hid}» gibt es nicht.")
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
    for key in ("about", "to", "refs"):
        values = body.get(key)
        first = values[0] if isinstance(values, list) and values else None
        first = first.get("object_id") if isinstance(first, dict) else first
        if isinstance(first, int):
            return first
    return None


def unpacked(value: Any) -> Any:
    """Eine Liste oder ein Objekt als JSON-Text (so nimmt es eine Form mit Datei) – ausgepackt."""
    if isinstance(value, str) and value[:1] in ("[", "{"):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def _numbers(value: Any) -> set[int]:
    """Alle Objektnummern in einem Wertesatz."""
    value = unpacked(value)
    if isinstance(value, int) and not isinstance(value, bool):
        return {value} if 100_000_001 <= value <= 999_999_999 else set()
    inner = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    return {n for v in inner for n in _numbers(v)}


def _wrong(db: Session, body: Any, out: Outcome) -> Outcome:
    """►►► **Fehlen darf etwas, falsch sein nichts.** ◄◄◄ Was fehlt, ergänzt der Mensch in der Maske. Trägt das Feld, das
    die Route abwies, aber einen Wert, oder nennt der Vorschlag einen Datensatz, den es nicht gibt, ist er **falsch**
    (``Outcome.wrong``): dann entsteht kein Vorschlag, und die KI korrigiert ihn sofort – sonst hinge er später beim
    Menschen. Eine Liste oder ein Objekt gilt als unvollständig: was darin nicht stimmt, sagt erst sein eigenes Feld."""
    if not incomplete(out):
        return out
    numbers = _numbers(body)
    unknown_ones = sorted(numbers - set(objects.types_of(db, numbers))) if numbers else []
    if unknown_ones:
        said = f"Einen Datensatz {', '.join(map(str, unknown_ones))} gibt es nicht."
        return replace(out, wrong=True, detail=said)
    return replace(out, wrong=any(_carries(body, key) for key in out.fields))


def _carries(body: Any, key: str) -> bool:
    """Steht an diesem Feld (``new_company.legal_form``, ``lines.0.price``) ein einzelner Wert?"""
    value = body
    for part in key.split("."):
        value = unpacked(value)
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return False
    return value not in (None, "") and not isinstance(value, (dict, list))


def _question(person_id: int, method: str, path: str, body: Any) -> Optional[str]:
    """►► **Was mit ``sure`` bestätigt wird** ◄◄ – eine Route, die zurückfragt, weist ohne ``sure`` mit 409 ``ask`` und der Frage ab.
    Setzt die KI es selbst, sähe die Person die Frage nie: darum ein Probelauf ohne ``sure``. ``None`` = nichts bestätigt, leer = keine
    Frage."""
    if not isinstance(body, dict) or not body.get("sure"):
        return None
    out = call(person_id, method, path, {k: v for k, v in body.items() if k != "sure"}, probe=True)
    return out.detail if out.code == "ask" else ""


def target_of(db: Session, path: str, body: Any, home: int) -> int:
    """►► **Der Datensatz, den ein Handgriff betrifft** – dort steht er im Verlauf. ◄◄ Nur einer, den es gibt: an einer
    falschen Nummer sähe ihn niemand, und niemand könnte ihn weglegen."""
    found = _path_target(path) or _body_target(body)
    return found if found and objects.types_of(db, [found]) else home


def _tried(db: Session, person: UserProfile, method: str, path: str, body: Any, line: str
           ) -> tuple[Optional[dict[str, Any]], Outcome]:
    """►► **Der Probelauf und was davon festgehalten wird** – EINE Stelle für «vorbereiten» und «ändern». ◄◄ ``None``
    = daraus wird kein Vorschlag, das ``Outcome`` sagt warum. Ging der Probelauf nach aussen (KI, Zahlung), ist er bis
    dorthin gelungen. Fehlen nur Werte und gibt es eine Maske, ergänzt die Person sie dort; ein falscher Wert
    (``_wrong``), eine Datei, die schon ein Dokument ist, und was sie nicht darf, wird nie einer."""
    op = operation_for(method, path)
    if op is None:
        return None, Outcome(400, detail=f"«{method} {path}» ist keine Handlung, die ein Vorschlag sein kann. "
                             "Schlage mit `handlungen` nach.", code="unknown_operation")
    wrong = unknown(op, body)
    if wrong:
        return None, Outcome(422, detail=wrong, code="unknown_field")
    out = _wrong(db, body, call(person.id, method, path, body, probe=True))
    if op.hand and out.ok and (out.data or {}).get("existed"):
        doc = out.data["document"]
        return None, Outcome(409, detail=(
            f"Diese Datei ist schon das Dokument {doc['object_id']} «{doc['art']} {doc['name']}». Nichts abzulegen; soll es "
            f"an einem weiteren Datensatz hängen: POST /api/v1/erp/documents/{doc['object_id']}/refs."))
    if not out.ok and not out.hand and not (incomplete(out) and opens(op, body) != "take"):
        return None, out
    lacks = incomplete(out)
    payload: dict[str, Any] = {"body": body, "line": " ".join(line.split())[:300],
                               "missing": out.detail if lacks else "", "missing_fields": out.fields if lacks else {}}
    payload["ask"] = _question(person.id, method, path, body)
    now = _now(method, path, body, person, db)
    # Wie es war, als er entstand – ``run`` überschreibt nichts Neueres.
    payload["seen"] = {k: now[k] for k in body if k in now} if now is not None else None
    return payload, out


def prepare(db: Session, person: UserProfile, *, method: str, path: str, body: Any, line: str,
            home: int, talk: Optional[int] = None, mcp: Optional[int] = None, message: Optional[int] = None) -> tuple[Optional[int], Outcome]:
    """►►► **Einen Vorschlag vorbereiten** – erst der Probelauf (als ``person``, ``_tried``), dann das Ereignis
    ``handgriff``. Geht er nicht, entsteht nichts, und das ``Outcome`` sagt warum (die KI korrigiert). ◄◄◄ **Derselbe
    noch einmal** (die Antwort kam nicht an, die KI wiederholt) ist derselbe: seine Nummer, keine zweite Karte."""
    payload, out = _tried(db, person, method, path, body, line)
    if payload is None:
        return None, out
    # Je Herkunft eine Sperre: das Gespräch im «+» hält seine Sitzung lange offen, Claude soll nicht darauf warten.
    locks.xact(db, locks.PROPOSE, talk or person.object_id)
    twin = next((h for h in open_of(db, person) if message is None and h.talk == talk and h.payload.get("method") == method
                 and h.payload.get("path") == path and dumps(h.payload.get("body")) == dumps(body)), None)
    if twin is not None:
        # Was er sah und was ihm fehlte, kann inzwischen anders sein – sonst wiese «Übernehmen» ihn ewig als veraltet ab.
        if any(dumps(twin.payload.get(k)) != dumps(payload.get(k)) for k in ("seen", "missing", "missing_fields", "ask")):
            _locked(db, twin.id)
            log.event(db, "handgriff.changed", twin.object_id, {"handgriff": twin.id, **payload}, kind="ai",
                      actor=person.object_id)
            db.flush()
        return twin.id, out
    payload.update(method=method, path=path)
    if talk is not None:
        payload["talk"] = talk
    if mcp is not None:
        payload["mcp"] = mcp
    if message is not None:
        payload["message"] = message
    return log.event(db, "handgriff", target_of(db, path, body, home), payload, kind="ai", actor=person.object_id), out


def change(db: Session, person: UserProfile, hid: int, *, values: dict[str, Any], without: list[str],
           line: str = "") -> tuple[bool, Outcome]:
    """►►► **Einen offenen Vorschlag ändern – dieselbe Nummer, dieselbe Handlung.** ◄◄◄ ``values`` ersetzt die
    genannten Felder ganz, ``without`` nimmt welche weg, alles andere bleibt. Der ganze Wertesatz läuft neu durch den
    Probelauf; geht er nicht, bleibt der Vorschlag, wie er war (``False``). Betrifft er danach einen anderen
    Datensatz, steht er dort: das Ereignis der Änderung trägt den neuen Ort (``PLACE_SQL``)."""
    assert_may(db, hid, person)
    _locked(db, hid)        # nie zugleich mit «Übernehmen» und «Weg»
    h = _assert_open(get(db, hid))
    old = h.payload.get("body")
    if not isinstance(old, dict):
        raise Conflict(f"Vorschlag «{hid}» trägt keine Werte, die sich einzeln ändern lassen.")
    gone = [k for k in without if k not in old]
    if gone:
        raise Invalid(f"Vorschlag «{hid}» hat kein Feld {', '.join(f'«{k}»' for k in gone)}.", field="ohne")
    body = {**{k: v for k, v in old.items() if k not in without}, **values}
    payload, out = _tried(db, person, h.payload["method"], h.payload["path"], body, line or h.payload.get("line") or "")
    if payload is not None:
        log.event(db, "handgriff.changed", target_of(db, h.payload["path"], body, h.object_id),
                  {"handgriff": h.id, **payload}, kind="ai", actor=person.object_id)
        db.flush()
    return payload is not None, out


def _locked(db: Session, hid: int) -> None:
    """Die Sperre des Vorschlags – höchstens ``LOCK_TIMEOUT`` lang gewartet, dann ein Satz statt eines Hängens
    (die KI ändert ihn gerade, ihre Antwort speichert erst am Schluss)."""
    try:
        with db.begin_nested():
            db.execute(text(f"SET LOCAL lock_timeout = '{LOCK_TIMEOUT}'"))
            locks.xact(db, locks.HANDGRIFF, hid)
            db.execute(text("SET LOCAL lock_timeout = DEFAULT"))
    except OperationalError as exc:
        if not _busy(str(exc)):
            raise
        raise Conflict("Der Vorschlag ist gerade in Arbeit – bitte gleich noch einmal.") from exc


def _assert_open(h: Handgriff) -> Handgriff:
    if not h.is_open:
        raise Conflict(f"Vorschlag «{h.id}» ist schon {'übernommen' if h.done else 'weggelegt'}.")
    return h


def _now(method: str, path: str, body: Any, viewer: UserProfile, db: Session) -> Optional[dict[str, Any]]:
    """►► **Wie der Datensatz jetzt ist, den eine Änderung trifft** – aus der Route, die ihn
    zeigt, oder ``None``. ◄◄ Hat die Zeile keine eigene (eine Anschrift, eine Position), steht sie in
    einer Liste ihres Datensatzes; die Angaben des Belegs zeigt sein Geld."""
    if method not in ("PATCH", "PUT") or not isinstance(body, dict):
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
            f"und den Vorschlag weglegen oder ändern lassen.",
                   code="stale", field=changed[0])


def incomplete(out: Outcome) -> bool:
    """►► **Es fehlen nur Werte** – die Route wies die Werte ab (400, 422), nicht die Person oder
    die Sache. Das ergänzt die Person; alles andere (Rechte, unbekannt, gesperrt) nie – auch kein
    Feld, das es an der Handlung gar nicht gibt (``unknown_field``): der Entwurf hätte keinen Platz
    dafür und liesse es still fallen (Testlauf 29.11.2026, B14). ◄◄"""
    return (out.status in (400, 422) and not out.hand and not out.wrong
            and out.code not in ("unknown_field", "unknown_operation"))


def run(db: Session, viewer: UserProfile, hid: int, rev: Optional[int] = None) -> tuple[Handgriff, Outcome]:
    """►►► **Übernehmen – am Datensatz, genau einmal, ganz oder gar nicht.** ◄◄◄ Die Person hat den
    Vorschlag dort geöffnet, wo er wirkt, und sieht, was er ändert (``changes``: alt → neu, wie es
    jetzt ist). Als ``viewer`` (seine Rechte), durch die echte Route. Abgewiesen wird, was nicht
    offen ist; was die Route abweist, sagt ihr Satz. ``rev`` = die Fassung, die sie sah."""
    h = _assert_open(assert_may(db, hid, viewer))
    if rev is not None and rev != h.rev:
        raise Conflict("Dieser Vorschlag wurde eben geändert. Bitte die Karte neu ansehen.", code="stale")
    op = operation_for(h.payload["method"], h.payload["path"])
    where = opens(op, h.payload.get("body"))
    if op is not None and (op.in_draft or where == "form" or _goes_out(op, h.payload.get("body"))):
        # Befund 06.12.2026: ein verfasster Vertrag «übernommen» – die Route speichert nichts, es
        # entstand nichts und niemand sagte es. Er entsteht im Entwurf, mit «Freigeben».
        # Ebenso, was hinausgeht oder ein Papier stellt: der Mensch sieht es, bevor es geschieht.
        raise Conflict(f"Vorschlag «{hid}» entsteht im Entwurf – öffnen und dort freigeben.", code="in_draft")
    _stale(h, viewer, db)

    def done(s: Session, data: Any) -> None:
        log.event(s, "handgriff.done", h.object_id, {"handgriff": h.id, "result": result_of(data)})
    # Vor ``release`` gelesen: danach lüde es ``viewer`` neu, und die Anfrage hielte eine zweite Verbindung, solange die Handlung läuft.
    me = viewer.id
    release(db)
    asks = _question(me, h.payload["method"], h.payload["path"], h.payload.get("body"))
    if asks and asks != h.payload.get("ask"):
        raise Conflict(f"Die Rückfrage lautet jetzt anders: {asks} Bitte den Vorschlag weglegen oder ändern lassen.", code="stale", field="sure")
    out = call(me, h.payload["method"], h.payload["path"], h.payload.get("body"), probe=False, done=done, once=h)
    db.expire_all()
    if not out.ok:      # die KI liest im Gespräch, woran es lag
        log.event(db, "handgriff.failed", h.object_id, {"handgriff": h.id, "detail": out.detail})
        release(db)         # die Abweisung selbst nimmt sonst alles zurück
    return get(db, hid), out


def drop(db: Session, viewer: UserProfile, hid: int, by: str = "person") -> Handgriff:
    """**Weg** – der Vorschlag geschieht nicht. Zweimal ist einmal; ausgeführt ist ausgeführt."""
    assert_may(db, hid, viewer)
    # Dieselbe Sperre wie «Übernehmen» (``_taken``): sonst könnten beide zugleich gelingen.
    _locked(db, hid)
    h = get(db, hid)
    if h.done is not None:
        raise Conflict(f"Vorschlag «{hid}» ist schon ausgeführt.")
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
    _locked(db, hid)
    h = _assert_open(get(db, hid))
    log.event(db, "handgriff.done", h.object_id, {"handgriff": h.id, "result": result,
                                                 "draft": True})
    db.flush()
    return get(db, hid)


#: Wo er steht: am Datensatz der jüngsten Fassung.
PLACE_SQL = """coalesce((SELECT x.object_id FROM log x WHERE x.event = 'handgriff.changed'
                     AND (x.payload ->> 'handgriff')::bigint = h.id ORDER BY x.id DESC LIMIT 1), h.object_id)"""
_OPEN_AT = f"""
SELECT h.id FROM log h
 WHERE h.event = 'handgriff' AND {PLACE_SQL} = :o
   AND h.id IN (SELECT y.id FROM log y WHERE y.event = 'handgriff' AND y.object_id = :o
                UNION SELECT (y.payload ->> 'handgriff')::bigint FROM log y
                       WHERE y.event = 'handgriff.changed' AND y.object_id = :o)
   AND ({PRIVATE_SQL} AND h.actor_id = :me OR {_FROM_MAIL_SQL})
   AND {OPEN_SQL}
 ORDER BY h.id"""


def open_at(db: Session, object_id: int, viewer: UserProfile) -> list[Any]:
    """►►► **Die offenen Handgriffe an einem Datensatz** – nur die
    eigenen (ein Gespräch ist privat), dazu die aus Mails, die ``viewer`` sieht. ◄◄◄"""
    from .proposal_view import view
    sees, more = lock.sql(viewer, "m")
    ids = [r.id for r in db.execute(text(_OPEN_AT.replace("{sees}", sees)),
                                         {"o": object_id, "me": viewer.object_id or 0, **more})]
    return view(db, load(db, ids), viewer)


_OPEN_WHERE = text(f"""
SELECT {PLACE_SQL} AS object_id, h.actor_id AS only,
       min(h.at) AS since FROM log h
 WHERE h.event = 'handgriff'
   AND {PRIVATE_SQL} AND h.actor_id IS NOT NULL
   AND {OPEN_SQL}
 GROUP BY 1, 2""")


_OPEN_OF = text(f"""
SELECT h.id FROM log h
 WHERE h.event = 'handgriff' AND {PRIVATE_SQL} AND h.actor_id = :me AND {OPEN_SQL}
 ORDER BY h.id""")


def open_of(db: Session, person: UserProfile) -> list[Handgriff]:
    """►► **Alle offenen Vorschläge einer Person** – aus jedem Gespräch, der älteste zuerst. ◄◄"""
    return load(db, [r.id for r in db.execute(_OPEN_OF, {"me": person.object_id or 0})])


def open_where(db: Session) -> list[Any]:
    """►► **Wo offene Vorschläge stehen** – je Datensatz (``object_id``) und Person
    (``only``), mit dem ältesten (``since``). Sie zählen dort in «zu tun» (EINE Abfrage). ◄◄"""
    return list(db.execute(_OPEN_WHERE))
