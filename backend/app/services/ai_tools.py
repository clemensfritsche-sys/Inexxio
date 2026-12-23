"""►►► **Die Lese-Werkzeuge der KI – sie liest genau als die Person, für die sie arbeitet.** ◄◄◄
(Projektakte «Die lernende Firma» §4.3; Inhaber 06.12.2026: EINE Regel)

Jedes Werkzeug bekommt **einen Betrachter ausdrücklich** (``tools_for(db, viewer)``) – mit
dessen Rechten und dessen Schloss (``services/viewers``) liest es:

* im **«+»** die Person, der das Gespräch gehört (``talk.answer``);
* in **Claude über MCP** die angemeldete Person (``mcp.tools``);

Nur was **ohne Person für alle gespeichert** wird – der Index des Wissens (``memory``) – liest als ``reader``: Rolle ``employee``, **ohne eigene
Nummer**, also nichts «Eigenes» und hinter einem Schloss nichts (nur Offenes). Fehlt der
Betrachter, gilt ``reader`` – nie «alles». Wer handelt, steht trotzdem im Log (``ai.call``).

Vier Werkzeuge, alle **nur lesend** (``tools_for``):

* ``find`` – «welchen Datensatz meinst du?»: Nummer ODER Name (``record_labels.search``, dieselbe
  Suche wie jedes Referenzfeld);
* ``record`` – das Wichtigste eines Datensatzes über die Route, die ihn einem Menschen zeigt;
  bei einem Dokument Text und Stichworte – nur, wenn der Betrachter es sehen darf (``access.may``);
* ``history`` – die neuesten Einträge seines Verlaufs (``history.page`` mit dem Betrachter:
  Dokumente nach ``access``, die Zeiterfassung nur selbst/Admin);
* ``wissen`` – im Wissen suchen, nach Bedeutung (``memory.search``: Notizen, Dokumente, Fälle –
  der Index hält nur Offenes).

Dazu ``erp_tools``: nachschlagen, abrufen, vorbereiten, ändern, weglegen – EINE Stelle für das «+» und
Claude. Es gibt keinen eigenen Weg an den Regeln vorbei: jedes Werkzeug fragt dieselben
Dienste wie die Oberfläche. Was der Betrachter nicht sehen darf, gibt es für die KI nicht.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Optional
from functools import lru_cache

from sqlalchemy.orm import Session

from ..models import (Document, DocumentRef, UserProfile)
from . import access, record_labels
from .ai import Tool, ToolFailed
from ..core import clock
from ..domain.errors import Forbidden, Rejected
from ..domain import policy

#: ►► **Wo die KI einen Datensatz liest: die Route, die ihn auch einem Menschen zeigt** – mit
#: denselben Rechten und derselben Auswahl der Felder; eine neue Spalte erreicht sie nur, wenn die
#: Route sie zeigt. (Dokumente: ``_document`` – dazu der gelesene Text, nach ``access``.) ◄◄
ROUTES: dict[str, str] = {
    "user": "/api/v1/erp/records/{}",
    "organization": "/api/v1/admin/companies/{}",
    "template": "/api/v1/erp/templates/{}",
    "order": "/api/v1/erp/orders/{}",
    "article": "/api/v1/erp/articles/{}",
    "piece": "/api/v1/erp/pieces/{}",
}
#: So viel einer Antwort geht an die KI (Zeichen).
RECORD_MAX = 6000

#: So viele Einträge des Verlaufs gibt ``history`` höchstens.
HISTORY_LIMIT = 20
_CUT = 600


def _pruned(v: Any) -> Any:
    """Ohne Leeres – was nichts sagt, kostet nur."""
    if isinstance(v, dict):
        out = {k: _pruned(x) for k, x in v.items()}
        return {k: x for k, x in out.items() if x not in (None, "", [], {})}
    if isinstance(v, list):
        return [x for x in (_pruned(x) for x in v) if x not in (None, "", [], {})]
    return v


def _not_found(object_id: Any) -> str:
    return f"Datensatz {object_id} nicht gefunden (oder nicht sichtbar)."


def _document(db: Session, viewer: UserProfile, object_id: int) -> str:
    doc = db.query(Document).filter(Document.object_id == object_id).first()
    if doc is None:
        return _not_found(object_id)
    refs = db.query(DocumentRef).filter(DocumentRef.document_id == doc.id,
                                        DocumentRef.is_active.is_(True)).all()
    if not access.may(viewer, refs, viewers=doc.viewers):
        return _not_found(object_id)
    names = record_labels.labels(db, [r.object_id for r in refs])
    lines = [f"Dokument {object_id}", f"art: {doc.art}", f"name: {doc.name}",
             f"angelegt: {doc.created_at.isoformat() if doc.created_at else ''}"]
    if doc.deleted_at:
        lines.append(f"gelöscht: {doc.deleted_at.isoformat()} ({doc.delete_reason or ''})")
    lines += [f"hängt an: {names[r.object_id].label if r.object_id in names else r.object_id} "
              f"({r.object_id})" for r in refs]
    if doc.keywords:
        lines.append(f"stichworte: {doc.keywords[:400]}")
    if doc.facts:
        lines.append("angaben: " + "; ".join(f"{k}: {v}" for k, v in list(doc.facts.items())[:30]))
    if doc.text:
        lines.append("text: " + doc.text[:3000])
    if doc.mime == "application/pdf":
        lines.append(f"jede Seite ganz: abrufen /api/v1/erp/documents/{object_id}/pages/<n> "
                     f"(n = 1 … Seitenzahl; liest auch eine Seite, die beim Einlesen fehlte)")
    return "\n".join(lines)


def record(db: Session, viewer: UserProfile, object_id: Any) -> str:
    """Das Wichtigste eines Datensatzes – mit den Rechten von ``viewer``."""
    try:
        oid = int(object_id)
    except (TypeError, ValueError):
        return _not_found(object_id)
    found = record_labels.labels(db, [oid]).get(oid)
    if found is None or not policy.is_staff(viewer):
        return _not_found(oid)
    if found.type == "document":
        return _document(db, viewer, oid)
    from . import handgriff
    out = handgriff.look(ROUTES[found.type].format(oid), viewer=viewer, db=db)
    if not out.ok:
        return _not_found(oid)
    text = json.dumps(_pruned(out.data), ensure_ascii=False, default=str, separators=(",", ":"))
    return f"{found.label} ({oid})\n" + (text if len(text) <= RECORD_MAX else text[:RECORD_MAX] + "…")


def entry_line(e: Any) -> str:
    """Ein Eintrag des Verlaufs als eine Zeile für die KI – knapp, ohne Formatierung."""
    when = e.at.isoformat(timespec="minutes")
    if e.message is not None:
        m = e.message
        who = getattr(m.sender, "name", "") or ""
        body = " ".join((m.body or "").split())
        if getattr(m, "quote", None):       # weitergeleitet: die Sache steht im Zitat
            body += " | Zitat: " + " ".join(m.quote.split())
        body = body[:_CUT]
        return f"{when} · Nachricht ({m.channel.label}) von {who} · «{m.subject or ''}»: {body}"
    if e.document is not None:
        d = e.document
        return f"{when} · Dokument {d.object_id}: {d.art} · {d.name}"
    c = e.change
    parts = []
    for r in c.rows:
        if r.event:
            parts.append(r.event + (" " + ", ".join(f"{k}={v}" for k, v in r.payload.items())
                                    if r.payload else ""))
        else:
            parts.append(f"{r.word or r.table} {r.action}: " + ", ".join(
                f"{ch.field} {ch.old or '∅'}→{ch.new or '∅'}" for ch in r.changes))
    who = c.actor_name or c.actor_kind
    return f"{when} · Änderung von {who}: " + "; ".join(parts)[:_CUT]


def history(db: Session, viewer: UserProfile, object_id: Any) -> str:
    """Die neuesten Einträge des Verlaufs – dieselbe Seite, die ``viewer`` sähe."""
    from . import history as hist
    try:
        oid = int(object_id)
        page = hist.page(db, oid, viewer, limit=HISTORY_LIMIT, quiet=True)
    except (TypeError, ValueError, Rejected):
        return _not_found(object_id)
    if not page.entries:
        return "Noch nichts im Verlauf."
    return "\n".join(entry_line(e) for e in page.entries)


def find(db: Session, viewer: UserProfile, q: Any) -> str:
    """Datensätze nach Nummer oder Name – wie jedes Referenzfeld."""
    if not policy.is_staff(viewer):
        return "Nichts gefunden."
    found = record_labels.search(db, str(q or ""))
    if not found:
        return "Nichts gefunden."
    return "\n".join(f"{r.object_id} · {r.label}" for r in found)


def reader() -> UserProfile:
    """►►► **Der gemeinsame Betrachter der KI** – die Rechte, die jedes Personal hat: Rolle
    ``employee``, keine eigene Nummer (nichts ist «seins»), nie gespeichert. ◄◄◄"""
    return UserProfile(role="employee")


def tools_for(db: Session, viewer: Optional[UserProfile] = None) -> list[Tool]:
    """►►► **Die Lese-Werkzeuge für einen Aufruf** – mit den Rechten und dem Schloss von
    ``viewer``, der Person, für die die KI arbeitet; ohne Person ``reader`` (nur Offenes). ◄◄◄"""
    viewer = viewer or reader()
    return [
        Tool("find", "Sucht Datensätze (Personen, Firmen, Aufträge, Vorlagen, Artikel, Stücke) nach "
                     "Objektnummer oder Name. Gibt «Nummer · Typ · Name» je Treffer.",
             {"q": {"type": "string", "description": "Nummer oder ein Teil des Namens"}},
             lambda a: find(db, viewer, a.get("q")), doing="sucht"),
        Tool("record", "Liest die Angaben eines Datensatzes (Person, Firma, Auftrag, Artikel, Dokument …) über "
                       "seine Objektnummer.",
             {"object_id": {"type": "integer", "description": "9-stellige Objektnummer"}},
             lambda a: record(db, viewer, a.get("object_id")), doing="liest"),
        Tool("history", "Liest die neuesten Einträge im Verlauf eines Datensatzes: Nachrichten, "
                        "Notizen, Dokumente, Änderungen.",
             {"object_id": {"type": "integer", "description": "9-stellige Objektnummer"}},
             lambda a: history(db, viewer, a.get("object_id")), doing="liest den Verlauf von"),
        Tool("wissen", "Sucht im Wissen der Firma nach Bedeutung (nicht nach Wörtern): Notizen, "
                       "Dokumente und frühere Entscheide – je Treffer Datum, Datensatz, Inhalt. "
                       "Für «gab es das schon?», «wie war das damals?».",
             {"frage": {"type": "string", "description": "Worum es geht, in eigenen Worten"}},
             lambda a: _knowledge(db, a.get("frage")), doing="sucht im Wissen:"),
    ]


def _op_line(o: Any) -> str:
    return (f"{o.key} – {o.summary}" + (" (lesen: `abrufen`)" if o.method == "GET" else "")
            + (" (nur Admin)" if o.admin else "") + (" (mit Datei: im Entwurf)" if o.hand else " (im Entwurf)" if o.draft else ""))


@lru_cache(maxsize=1)
def common() -> str:
    """►► **Was am häufigsten gebraucht wird** – anlegen, wofür es eine Maske gibt, und die Nachricht. ◄◄ Aus den
    Routen, nie gepflegt; alles Übrige schlägt die KI mit `handlungen` nach."""
    from . import handgriff
    keys = (*handgriff._MASKS, handgriff._MESSAGES, "GET /api/v1/erp/records/{object_id}/orders")
    return ("Häufig gebraucht (`vorbereiten`, Felder mit `handlung`; alles andere findest du mit `handlungen`):\n"
            + "\n".join(_op_line(o) for o in (*handgriff.operations(), *handgriff.reads()) if o.key in keys))


def erp_tools(db: Session, person: UserProfile, *, home: int, source: tuple[str, int],
              where: Callable[[int], str] = lambda hid: "") -> list[Tool]:
    """►►► **Was das ERP kann – EINE Stelle für jede KI** (das «+», Claude über MCP):
    nachschlagen, abrufen (eine lesende Route mit den Rechten von ``person``), vorbereiten
    (Probelauf als ``person``, dann ein Vorschlag am Datensatz; ``home`` = wo er ohne eigenes Ziel
    steht, ``source`` = woher – ``("talk", id)`` · ``("mcp", grant)``; ``where``
    hängt an, wo ihn die Person findet). Ausführen gehört nicht hierher – das tut die Person.
    Ändern und weglegen lässt sich nur ein Vorschlag **dieser Person**, aus jedem Gespräch (`vorschlaege` zeigt sie):
    ändern löst nichts aus, und «Übernehmen» gilt nur für die Fassung, die sie sah. Was nicht geht, ist ein ``ToolFailed`` – die KI liest es als Fehler. ◄◄◄"""
    from . import handgriff
    key, origin = source

    def own(a: dict[str, Any]) -> int:
        hid = int(a.get("handgriff") or 0)
        if handgriff.assert_may(db, hid, person).actor_id != person.object_id:
            raise Forbidden(f"Vorschlag «{hid}» gehört jemand anderem – ändern und weglegen kannst du nur eigene von "
                            f"{person.display_name}.")
        return hid

    def mine(a: dict[str, Any]) -> str:
        from . import proposal_view, talk
        cards = proposal_view.view(db, handgriff.open_of(db, person), person, fresh=False)
        return "\n".join(f"{clock.stamp(h.at)}, bei {h.object_id} {h.label}: {talk.proposal_line(db, h)}"
                         for h in cards) or "Keine offenen Vorschläge."

    def drop(a: dict[str, Any]) -> str:
        return f"Vorschlag {handgriff.drop(db, person, own(a), by='ai').id} ist weggelegt."

    def values_of(a: dict[str, Any]) -> Any:
        try:
            return json.loads(a.get("werte_json") or "null")
        except ValueError as exc:
            raise ToolFailed(f"Die Werte sind kein JSON: {exc}") from exc

    def said(hid: Optional[int], out: Any, done: str) -> str:
        if hid is None:
            lacks = handgriff.incomplete(out)
            raise ToolFailed(
                f"{'Es fehlt etwas' if lacks else 'Ein Wert ist falsch' if out.wrong else f'Geht nicht ({out.status})'}: {out.detail}"
                + (" Korrigiere ihn und bereite noch einmal vor." if out.wrong else "")
                + (" Weisst du es nicht sicher, frag die Person danach – rate nie." if lacks or out.wrong else ""))
        if handgriff.incomplete(out):
            return (f"{done} als Vorschlag {hid}, noch unvollständig: {out.detail} Die Person ergänzt es in "
                    f"der Maske; sag ihr, was fehlt.{where(hid)}")
        return f"{done} als Vorschlag {hid}.{where(hid)}"

    def find_ops(a: dict[str, Any]) -> str:
        found = handgriff.find(str(a.get("woerter") or ""))
        return "\n".join(_op_line(o) for o in found) or "Nichts."

    def fetch(a: dict[str, Any]) -> str:
        try:
            params = json.loads(a.get("abfrage_json") or "null") or {}
        except ValueError as exc:
            raise ToolFailed(f"Die Abfrage ist kein JSON: {exc}") from exc
        out = handgriff.look(str(a.get("pfad") or ""), params if isinstance(params, dict) else {},
                             viewer=person, db=db)
        if not out.ok:
            raise ToolFailed(f"Geht nicht ({out.status}): {out.detail}")
        return json.dumps(out.data, ensure_ascii=False, default=str)

    def describe(a: dict[str, Any]) -> str:
        op = handgriff.operation(str(a.get("handlung") or ""))
        if op is None:
            return "Diese Handlung gibt es nicht – schlage mit `handlungen` nach."
        return f"{op.key}\n{op.summary}\nWerte (JSON-Schema): {json.dumps(op.schema, ensure_ascii=False)}"

    def prepared(a: dict[str, Any]) -> str:
        method, _, path = str(a.get("handlung") or "").partition(" ")
        hid, out = handgriff.prepare(db, person, method=method, path=str(a.get("pfad") or path), body=values_of(a),
                                     line=str(a.get("zeile") or ""), home=home, **{key: origin})
        return said(hid, out, "Vorbereitet")

    def changed(a: dict[str, Any]) -> str:
        hid, values = own(a), values_of(a) or {}
        if not isinstance(values, dict):
            raise ToolFailed("Die Werte sind ein JSON-Objekt: nur die Felder, die sich ändern.")
        ok, out = handgriff.change(db, person, hid, values=values, without=[str(x) for x in a.get("ohne") or []],
                               line=str(a.get("zeile") or ""))
        return said(hid if ok else None, out, "Geändert")

    return [
        Tool("handlungen", "Was das ERP kann und zeigt, zu Stichwörtern: Schlüssel und Satz "
             "(lesende mit `abrufen`, schreibende mit `vorbereiten`).",
             {"woerter": {"type": "string"}}, find_ops, doing="schlägt nach:"),
        Tool("handlung", "Felder einer Handlung bzw. Angaben einer Abfrage (Schlüssel "
             "«METHODE /pfad»).", {"handlung": {"type": "string"}}, describe,
             doing="liest die Handlung"),
        Tool("abrufen", "Lesen, was das ERP zeigt – eine lesende Route (`GET`). `pfad` konkret "
             "(Platzhalter durch Nummern ersetzt), `abfrage_json` die Abfrage als JSON-Objekt "
             "(oder {}).",
             {"pfad": {"type": "string"}, "abfrage_json": {"type": "string"}}, fetch,
             doing="ruft ab:"),
        Tool("vorbereiten", "Einen Vorschlag vorbereiten – mit Probelauf; die Person öffnet und "
             "übernimmt ihn selbst. `handlung` ist der Schlüssel, `pfad` der konkrete Pfad "
             "(Platzhalter durch Nummern ersetzt), `werte_json` die Werte als JSON, `zeile` ein "
             "kurzer Satz in Alltagssprache, was geschieht, mit dem Namen (nie Zahlen aus Bank oder Buchhaltung: ihn "
             "liest später das ganze Personal). **Was zusammengehört, ist EIN Vorschlag:** "
             "eine Person mit ihrer neuen Firma ist `POST /api/v1/erp/records` mit `new_company`, die Anschrift der Firma "
             "gleich dabei in `addresses` (`account` «business»). Fehlt sonst ein Datensatz, den es noch nicht gibt: lass das Feld "
             "weg, die Person wählt ihn in der Maske. **Was du weisst und ein Feld hat, gehört gleich hinein** "
             "(Telefon, Anschrift, UID aus Mail, Rechnung, Impressum) – die Quelle nennst du in der "
             "`zeile`.",
             {"handlung": {"type": "string"}, "pfad": {"type": "string"},
              "werte_json": {"type": "string"}, "zeile": {"type": "string"}},
             prepared, doing="bereitet vor:", shows="zeile", reads=False),
        Tool("vorschlaege", "Alle offenen Vorschläge der Person, auch aus früheren Gesprächen: Datum, Datensatz, Nummer in [], "
             "Werte und was fehlt. Zum Nachsehen und Aufräumen; weggelegt wird nur, was die Person nicht mehr will.",
             {}, mine, doing="liest die offenen Vorschläge"),
        Tool("aendern", "Einen eigenen offenen Vorschlag ändern – er behält seine Nummer, nichts entsteht doppelt. "
             "`werte_json`: nur die Felder, die sich ändern (eine Liste immer ganz); `ohne`: Felder, die wegfallen; "
             "`zeile`: der neue Satz, wenn der alte nicht mehr stimmt.",
             {"handgriff": {"type": "integer"}, "werte_json": {"type": "string"},
              "ohne": {"type": "array", "items": {"type": "string"}}, "zeile": {"type": "string"}},
             changed, doing="ändert Vorschlag", reads=False),
        Tool("weglegen", "Einen eigenen Vorschlag weglegen – die Person will ihn nicht.",
             {"handgriff": {"type": "integer"}}, drop, doing="legt weg: Vorschlag", reads=False),
    ]


def _knowledge(db: Session, question: Any) -> str:
    from . import memory
    return memory.as_lines(memory.search(db, str(question or ""), actor=None))
