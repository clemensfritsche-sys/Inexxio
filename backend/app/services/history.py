"""►►► **Der Verlauf – ein Verlauf für jeden Datensatz** (Projektakte «Die lernende Firma»
§4.2, Schritt 2.5). ◄◄◄

Jede Nummer hat einen Verlauf, gemischt nach Zeit und **in Seiten** (die neuesten 30, ältere
beim Rollen – er wächst nie mit):

* **Nachrichten** (Mail, Anruf, intern, Notiz) – an denen der Datensatz beteiligt ist
  (``communication.scope``: eine Person als Absenderin oder Partei, eine Firma über ihre
  Personen, jeder andere Datensatz über «Betrifft»);
* **Dokumente**, die an ihm hängen (aktive ``document_refs``, ``access.visible``);
* **Änderungen** aus dem Log an seiner Nummer – je Handlung (``request_id``) ein Block,
  technisch: wer · wann · Tabelle · ``feld: alt → neu``; Ereignisse mit Namen und ihren
  einfachen Angaben. Keine Sätze je Ereignis, übersetzt werden nur die Tabellennamen
  (``domain/log.TABLE_WORDS``).

**Die Reihenfolge** ist (Zeit, Art, Nummer), absteigend; der Cursor ``before`` ist genau
dieser Schlüssel. Jede Quelle liefert, was vor ihm liegt – so bleibt eine Seite stabil, auch
wenn mehrere Einträge dieselbe Zeit tragen.

**Sichtbarkeit:** wer einen Datensatz öffnen darf, sieht seinen ganzen Verlauf – mit den
Regeln, die schon gelten: Dokumente nach ``access`` (auch das Dokument selbst), die
Zeiterfassung einer Person nur sie selbst und der Admin (``time_book.may_see``).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable, Literal, Optional

from sqlalchemy import text, tuple_
from sqlalchemy.orm import Session

from ..domain import door_links, policy
from ..domain.log import EVENTS_HIDDEN, TABLE_WORDS
from ..models import Document, DocumentRef, Order, UserProfile
from ..schemas.history import (ChangeBlock, DocumentEntry, FieldChange, HistoryEntry,
                               HistoryPage, LogRow)
from . import access, communication, record_labels
from ..domain.errors import Invalid, NotFound

#: ►►► **Was der Verlauf aus dem Log NICHT zeigt – die eine Ausnahmeliste.** ◄◄◄
#: * ``messages``, ``message_parties`` – jede Nachricht steht schon als Nachricht da; ihre
#:   Zeilen im Log wären dieselbe Sache ein zweites Mal; ``message_copies`` und ``mail_senders`` gehören zum Postfach.
#: * ``objects`` – die Vergabe einer Nummer: Rauschen (die Zeile des Datensatzes sagt es).
#: * ``webauthn_challenges`` – je Anmeldung eine Wegwerf-Frage: Rauschen.
#: * ``task_focus``, ``task_takes`` – wer gerade welche Aufgabe hat: Rauschen; die Stunden zeigt der Auftrag.
#: * ``bank_lines`` – je Kontoauszug viele; der Auszug steht da, die Zeilen zeigt der Abschnitt «Bank».
#: * ``ledger_posts`` – je festgeschriebenem Monat viele; der Monat steht da, die Buchungen zeigt «Bilanz und Gewinn».
#: ``documents``/``document_refs`` stehen im Log an der Nummer des **Dokuments** (nicht am
#: Datensatz, an dem es hängt) – dort sind sie seine eigenen Änderungen, keine Doppelung.
#: Ereignisse (``action = 'event'``) zeigt er – ausser denen der KI (``domain/log.EVENTS_HIDDEN``).
HIDDEN = frozenset({"messages", "message_parties", "message_copies", "mail_senders", "mail_links", "objects", "webauthn_challenges", "task_focus",
                    "task_takes", "bank_lines", "ledger_posts"})
_EVENTS = sorted(EVENTS_HIDDEN)
#: Stempel: vier und mehr je Tag – sie stehen im Abschnitt «Zeit», mit ihrer Korrektur an der
#: Zeile. Absenzen, Buchungen und Rücknahmen zeigt der Verlauf weiter; das Log hält alles.
_STAMPS = ["in", "out"]
#: Was die Maschine laufend schreibt: der Abgleich des Postfachs (alle 5 Minuten eine Zeile). Verborgen ist nur, was sie
#: selbst schrieb – verbindet oder trennt ein Mensch das Postfach, steht es da.
MACHINE = frozenset({"mailboxes"})
#: Zeiterfassung, Anstellung und Personalangaben einer Person sieht nur sie selbst und der Admin.
PRIVATE = frozenset({"time_entries", "time_contracts", "staff_facts", "wage_slips", "pay_lines"})
#: Die Sätze einer Gesellschaft (Lohn), ihr AHV-Akonto, die MWST-Abrechnung, die Bank und die Konten bei einem Anbieter
#: sieht nur der Admin.
ADMIN_ONLY = frozenset({"pay_rates", "pay_akontos", "vat_entries", "vat_releases", "bank_accounts",
                        "bank_statements", "bank_lines", "bank_explanations", "takeovers",
                        "ledger_moves", "ledger_closings", "ledger_posts", "year_entries", "logins"})
#: Die Ereignisse des Lohns (``pay.*``: Freigabe, Datei, bezahlt, Akonto, Spesen …) und der MWST (``vat.*``) ebenso – EINE
#: Regel über das Präfix, kein Verzeichnis, das ein neues Ereignis vergessen könnte.
ADMIN_EVENT_PREFIX = ("pay.", "vat.", "books.")

#: Die Art eines Eintrags und ihr Rang bei gleicher Zeit (höher = weiter unten, neuer).
Kind = Literal["change", "document", "message"]
RANK: dict[str, int] = {"change": 0, "document": 1, "message": 2}
#: Bei einer neuen Zeile nichts zeigen, was jede hat.
_ROUTINE = frozenset({"id", "created_at", "updated_at"})
#: So lang wird ein Wert höchstens gezeigt.
_CUT = 200
#: Felder, die einen Schritt des Auftrags nennen.
_STEP = ("step", "after_step")
#: So viele Angaben eines Ereignisses höchstens.
_PAYLOAD = 8
_BIG = 2 ** 62

Key = tuple[datetime, int, int]


def _key(at: datetime, kind: str, ident: int) -> str:
    return f"{at.isoformat()}~{RANK[kind]}~{ident}"


def parse(cursor: Optional[str]) -> Optional[Key]:
    if not cursor:
        return None
    try:
        at, rank, ident = cursor.split("~")
        return datetime.fromisoformat(at), int(rank), int(ident)
    except ValueError as exc:
        raise Invalid(f"Cursor «{cursor}» ist ungültig.") from exc


def _bound(before: Optional[Key], kind: str) -> Optional[tuple[datetime, int]]:
    """Der Cursor in der Sprache einer Quelle: (Zeit, Nummer) – geliefert wird, was davor
    liegt. Bei gleicher Zeit entscheidet der Rang der Art, dann die Nummer."""
    if before is None:
        return None
    at, rank, ident = before
    mine = RANK[kind]
    return (at, _BIG) if mine < rank else (at, ident) if mine == rank else (at, 0)


# ─── Der Wert eines Feldes ────────────────────────────────────────────────────────────

def _text(v: Any) -> Optional[str]:
    if v is None:
        return None
    # Ohne Links, die für jemanden handeln – vor dem Kürzen, sonst bliebe ein halber stehen.
    s = door_links.strip(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
    return s if len(s) <= _CUT else s[:_CUT] + "…"


def _empty(v: Any) -> bool:
    return v is None or v == "" or v == [] or v == {}


def _changes_of(action: str, changes: Optional[dict[str, Any]]) -> list[FieldChange]:
    """``feld: alt → neu`` – aus dem, was der Trigger schrieb: bei ``update`` (auch dem
    weichen Löschen) Paare, bei ``insert`` die Werte, bei ``delete`` die alten Werte."""
    if not changes:
        return []
    pairs = action == "update" or isinstance(changes.get("is_active"), list)
    out = []
    for field, v in changes.items():
        if pairs and isinstance(v, list) and len(v) == 2:
            out.append(FieldChange(field=field, old=_text(v[0]), new=_text(v[1])))
        elif not pairs and field not in _ROUTINE and not _empty(v):
            new, old = (None, _text(v)) if action == "delete" else (_text(v), None)
            out.append(FieldChange(field=field, old=old, new=new))
    return out


def _step_names(db: Session, oid: int, changes: list[dict[str, Any]]) -> Callable[[FieldChange], FieldChange]:
    """Ein Schritt eines Auftrags steht mit Platz und Namen da («2. Schweissen»), nicht mit seiner festen Nummer (R86)."""
    from . import steps
    order = db.query(Order).filter(Order.object_id == oid).first() if any(f in c for c in changes for f in _STEP) else None
    if order is None:
        return lambda c: c
    line = steps.load(db, order).steps

    def said(v: Optional[str]) -> Optional[str]:
        return (steps.label(line, int(v)) or v) if v and v.isdigit() else v
    return lambda c: c.model_copy(update={"old": said(c.old), "new": said(c.new)}) if c.field in _STEP else c


def _payload_of(payload: Optional[dict[str, Any]]) -> dict[str, str]:
    """Die einfachen Angaben eines Ereignisses (Text, Zahl, ja/nein) – roh, ohne Satz."""
    out: dict[str, str] = {}
    for k, v in (payload or {}).items():
        if isinstance(v, (str, int, float, bool)) and len(out) < _PAYLOAD:
            out[k] = _text(v) or ""
    return out


# ─── Die drei Quellen ─────────────────────────────────────────────────────────────────

#: Welche Zeilen des Logs der Betrachter sieht – EINE Bedingung für alle drei Stellen; ``{l}`` ist der Name der Tabelle.
_SEEN = """(CASE WHEN {l}action = 'event' THEN {l}event <> ALL(:hidden_events) AND NOT ({l}event LIKE ANY(:hidden_like))
       ELSE {l}table_name <> ALL(:hidden)
            AND NOT ({l}table_name = 'time_entries' AND coalesce({l}changes ->> 'kind', '') = ANY(:stamps)) AND NOT ({l}actor_kind = 'system' AND {l}table_name = ANY(:machine)) END)"""

#: Gruppiert wird nur ein Fenster der neuesten sichtbaren Zeilen (``_SCAN`` je gesuchtem Block):
#: sonst kostete jede Seite so viel wie das ganze Leben des Datensatzes.
_SCAN = 200

_BLOCKS = text(f"""
SELECT request_id, max(at) AS at, max(id) AS id FROM (
  SELECT request_id, at, id FROM log
   WHERE object_id = :o AND at <= :bat AND {_SEEN.format(l='')}
   ORDER BY at DESC, id DESC LIMIT :scan) w
 GROUP BY request_id
HAVING (max(at), max(id)) < (:bat, :bid)
   -- Eine Handlung über mehrere Transaktionen (der Mail-Abgleich) steht dort, wo ihre
   -- jüngste Zeile steht – liegt die schon vor dem Cursor, war sie auf einer früheren Seite.
   AND NOT EXISTS (SELECT 1 FROM log l
                    WHERE l.request_id = w.request_id AND l.object_id = :o
                      AND {_SEEN.format(l='l.')}
                      AND (l.at, l.id) >= (:bat, :bid))
 ORDER BY 2 DESC, 3 DESC LIMIT :n""")

_ROWS = text(f"""
SELECT request_id, actor_kind, actor_id, source, action, table_name, row_key, event,
       changes, payload FROM log
 WHERE object_id = :o AND request_id::text = ANY(:r) AND {_SEEN.format(l='')}
 ORDER BY id""")


def _changes(db: Session, oid: int, hidden: list[str], before: Optional[Key], n: int,
             machine: list[str], like: tuple[str, ...] = ()) -> list[HistoryEntry]:
    bound = _bound(before, "change") or (datetime(9999, 1, 1, tzinfo=timezone.utc), _BIG)
    blocks = db.execute(_BLOCKS, {"o": oid, "hidden": hidden, "hidden_events": _EVENTS,
                                  "hidden_like": list(like), "machine": machine, "stamps": _STAMPS, "bat": bound[0],
                                  "bid": bound[1], "n": n, "scan": n * _SCAN}).all()
    if not blocks:
        return []
    rows: dict[Any, list[Any]] = {}
    for r in db.execute(_ROWS, {"o": oid, "hidden": hidden, "hidden_events": _EVENTS,
                                "hidden_like": list(like), "machine": machine, "stamps": _STAMPS,
                                "r": [str(b.request_id) for b in blocks]}):
        rows.setdefault(r.request_id, []).append(r)
    actors = _names(db, {r[0].actor_id for r in rows.values() if r[0].actor_id})
    named = _step_names(db, oid, [r.changes for rs in rows.values() for r in rs if r.changes])
    out = []
    for b in blocks:
        rs = rows.get(b.request_id, [])
        head = rs[0]
        out.append(HistoryEntry(
            key=_key(b.at, "change", b.id), kind="change", at=b.at,
            change=ChangeBlock(
                actor_kind=head.actor_kind, actor_id=head.actor_id,
                actor_name=actors.get(head.actor_id), source=head.source,
                rows=[LogRow(action=r.action, table=r.table_name,
                             word=TABLE_WORDS.get(r.table_name or ""), row=r.row_key,
                             event=r.event, changes=[named(c) for c in _changes_of(r.action, r.changes)],
                             payload=_payload_of(r.payload)) for r in rs])))
    return out


def _documents(db: Session, oid: int, viewer: UserProfile, before: Optional[Key], n: int
               ) -> list[HistoryEntry]:
    q = (db.query(DocumentRef.id, DocumentRef.created_at, DocumentRef.part, DocumentRef.field,
                  Document.object_id, Document.art, Document.name, Document.deleted_at)
         .join(Document, Document.id == DocumentRef.document_id)
         .filter(DocumentRef.object_id == oid, DocumentRef.is_active.is_(True)))
    bound = _bound(before, "document")
    if bound is not None:
        q = q.filter(tuple_(DocumentRef.created_at, DocumentRef.id) < bound)
    rows = access.visible(q, viewer).order_by(
        DocumentRef.created_at.desc(), DocumentRef.id.desc()).limit(n).all()
    return [HistoryEntry(key=_key(r.created_at, "document", r.id), kind="document",
                         at=r.created_at,
                         document=DocumentEntry(object_id=r.object_id, art=r.art, name=r.name,
                                                part=r.part, field=r.field,
                                                deleted=r.deleted_at is not None))
            for r in rows]


def _messages(db: Session, oid: int, viewer: UserProfile, before: Optional[Key], n: int
              ) -> list[HistoryEntry]:
    found, sizes = communication.page(db, communication.scope(db, oid),
                                      _bound(before, "message"), n, viewer)
    built = {m.id: m for m in communication.load(db, [i for i, _ in found], viewer)}
    out = []
    for i, at in found:
        m = built[i]
        m.recipients = sizes.get(i, 0)
        out.append(HistoryEntry(key=_key(at, "message", i), kind="message", at=at, message=m))
    return out


def _names(db: Session, ids: set[int]) -> dict[int, str]:
    return {k: r.name if r.type == "user" else r.label
            for k, r in record_labels.labels(db, ids).items()}


# ─── Die Seite ─────────────────────────────────────────────────────────────────────────

def assert_visible(db: Session, oid: int, viewer: UserProfile) -> Optional[UserProfile]:
    """Wer den Datensatz öffnen darf, sieht seinen Verlauf. Gibt die Person zurück, wenn der
    Datensatz eine ist (ihre Zeiterfassung hat eine eigene Regel)."""
    found = record_labels.labels(db, [oid]).get(oid)
    if found is None:
        raise NotFound(f"Datensatz «{oid}» gibt es nicht.")
    if found.type == "document":
        doc = db.query(Document).filter(Document.object_id == oid).one()
        refs = db.query(DocumentRef).filter(DocumentRef.document_id == doc.id,
                                            DocumentRef.is_active.is_(True)).all()
        if not access.may(viewer, refs, viewers=doc.viewers):
            raise NotFound(f"Datensatz «{oid}» gibt es nicht.")
    if found.type == "user":
        return db.query(UserProfile).filter(UserProfile.object_id == oid).one()
    return None


def page(db: Session, oid: int, viewer: UserProfile, *, before: Optional[str] = None,
         limit: int = communication.PAGE, kind: Optional[Kind] = None, quiet: bool = False) -> HistoryPage:
    """►►► **Eine Seite des Verlaufs** – die ``limit`` neuesten Einträge vor ``before``. ◄◄◄
    Jede Quelle liefert höchstens ``limit + 1``; gemischt wird nach (Zeit, Art, Nummer), und
    ob es weitergeht, sagt der eine Eintrag zu viel.

    **Mit ``kind`` nur diese Art** (die Filter der Oberfläche) – gewählt wird hier, nicht im Browser: sonst bestünde eine
    Seite aus lauter Verborgenem, und die Oberfläche lüde Seite um Seite nach, ohne dass etwas erscheint. ``quiet`` = ohne
    das, was die Maschine laufend schreibt (``MACHINE``) – für die Oberfläche und die KI."""
    from .time_book import may_see
    person = assert_visible(db, oid, viewer)
    cursor = parse(before)
    hidden = set(HIDDEN)
    if person is not None and not may_see(viewer, person):
        hidden |= PRIVATE
    like: tuple[str, ...] = ()
    if not policy.is_admin(viewer):
        hidden |= ADMIN_ONLY
        like = tuple(f"{p}%" for p in ADMIN_EVENT_PREFIX)
    n = limit + 1
    merged: list[HistoryEntry] = []
    if kind in (None, "change"):
        merged += _changes(db, oid, sorted(hidden), cursor, n, sorted(MACHINE) if quiet else [], like=like)
    if kind in (None, "document"):
        merged += _documents(db, oid, viewer, cursor, n)
    if kind in (None, "message"):
        merged += _messages(db, oid, viewer, cursor, n)
    merged.sort(key=lambda e: (e.at, RANK[e.kind], int(e.key.rsplit("~", 1)[1])), reverse=True)
    shown = merged[:limit]
    return HistoryPage(entries=shown,
                       before=shown[-1].key if len(merged) > limit and shown else None)
