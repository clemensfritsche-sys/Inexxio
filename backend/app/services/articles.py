"""►►► **Der Artikel – EINE Stelle** (Zielbild Fassung 9 §3.1, §5.5; R9, R19–R23; Bauplan E8). ◄◄◄

Ein Artikel entsteht und ändert sich **nur über freigegebene Fassungen** «<Nummer>-<n>» (``services/versions``,
dieselbe Tabelle und Sperre wie die Vorlage). Einen gespeicherten Entwurf gibt es nicht: er lebt im Browser, «Fassung
freigeben» nimmt ihn im Aufruf entgegen, «Prüfen» (``check``) sagt vorher Lücken, Vergleich und was geschieht.

- **«Passt das neue Teil überall, wo das alte hinging?»** (R20) – ab der zweiten Fassung Pflicht ohne Vorbelegung:
  «Ja» → die nächste Fassung, die Vorfassung wird aufgebraucht (auf Wunsch spätestens bis zu einem Tag) oder gesperrt;
  «Nein» →
  ein **neuer Artikel** (``replaces_object_id``) mit Fassung -1, der alte zeigt «ersetzt durch» und ändert sich nicht
  mehr.
- **Die zweite Person** (R22, T9; Inhaber 21.12.2026): ist der Artikel sicherheitsrelevant und «austauschbar: Ja», gilt
  die Fassung erst, wenn eine **andere** Person mit der Fähigkeit zum Freigeben sie bestätigt (``confirm``); bis dahin
  gilt die alte. Immer Pflicht, nicht abschaltbar; extern per Link kommt mit E11.
- **Die Unterlagen** (Inhaber 30.12.2026): das 3D-Modell (``step``) ist Pflicht, Zeichnung, Zuschnitt (DXF) und weitere
  Dateien sind freiwillig (``files``). Beim Freigeben wird jede **neu gewählte** geprüft (``_papers``: gibt es sie, die
  richtige Sorte, offen für jedes Personal); danach stehen alle im Feld ihrer Fassung und bleiben – nie gelöscht,
  abgelöst oder vertraulich. Ein neues Modell verlangt je alte Unterlage «gilt weiter» (``art.stale``).
- **Onshape** (Inhaber 21.12.2026): der STEP-Abzug eines Teils wird ein Dokument am Artikel (``fetch_step``); mit der
  Freigabe steht er im Feld ``article.step`` (Teil ``article:<n>``) und ist eingefroren. Nach dem Speichern schreibt das
  ERP die Artikelnummer ans Teil (``onshape.write_number``); was geschah, steht an der Fassung (``onshape_states``:
  geschrieben · nicht geschrieben mit Grund – auch «nicht eingerichtet», nie still), «Noch einmal» an der gültigen
  (``rewrite``). Die Freigabe gilt in jedem Fall.
- **Die Merkmale** (``spec``) sind eine Liste; ``tags_in_use`` schlägt vor, was andere Artikel schon tragen.
- **Wie wir mit ihm umgehen** (Mindestbestand, Prüfintervall, Fristen, Garantie) ändert sich ohne Fassung
  (``update``). Was ein Betriebsmittel kostete und wie es abgeschrieben wird, steht am **Stück** (``services/assets``).
"""

from __future__ import annotations

import html
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..core import clock, outside, reading, report
from ..domain import article as art
from ..domain import number
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import Article, Document, DocumentRef, Log, UserProfile, Version, VersionConfirmation
from . import access, documents, log, lookup, objects, onshape, versions

NAME_MAX = 200
STEP_FIELD = "article.step"
FILE_FIELD = "article.file"
STEP_ART = "3D-Modell"

#: ►►► **Der Name eines Artikels, als SQL** – der seiner jüngsten Fassung, ohne Fassung der des Entwurfs. ◄◄◄
NAME = func.coalesce(
    select(Version.name).where(Version.thing_object_id == Article.object_id)
    .order_by(Version.n.desc()).limit(1).correlate(Article).scalar_subquery(),
    Article.name)


def step_part(n: int) -> str:
    """Der Teil, unter dem der STEP-Abzug der Fassung ``n`` am Artikel steht."""
    return f"article:{n}"


def file_part(n: int, doc: int) -> str:
    """Der Teil, unter dem eine weitere Unterlage der Fassung ``n`` am Artikel steht."""
    return f"article:{n}-{doc}"


def _name(raw: Any) -> str:
    name = str(raw or "").strip()
    if not name:
        raise Invalid("Ein Artikel braucht einen Namen.", field="name")
    if len(name) > NAME_MAX:
        raise Invalid(f"Der Name ist zu lang (höchstens {NAME_MAX} Zeichen).", field="name")
    return name


def get(db: Session, object_id: int) -> Article:
    found = by_object_id(db, object_id)
    if found is None:
        raise NotFound(f"Artikel «{objects.obj_nr(object_id)}» gibt es nicht.", field="article")
    return found


def name_of(db: Session, found: Article) -> str:
    last = versions.latest(db, found.object_id)
    return last.name if last is not None else (found.name or "")


def listing(db: Session, q: str = "", limit: int = 200, offset: int = 0) -> list[Article]:
    """Die Artikel, der jüngste zuerst – mit ``q`` nur, was Nummer oder Name trifft («100000245-2» sucht 100000245)."""
    return (db.query(Article).filter(lookup.matches(q, Article.object_id, NAME))
            .order_by(Article.id.desc()).offset(offset).limit(limit).all())


def expect(db: Session, rows: list[Article]) -> None:
    """Nach diesen Artikeln wird gleich gefragt (``core/reading.expect``) – sie selbst, was sie ersetzen, die Vorlagen
    ihrer Fristen und die Aufträge, bis zu denen eine Fassung aufgebraucht wird."""
    reading.expect("thing", (n for a in rows for n in (a.object_id, a.replaces_object_id) if n))
    reading.expect("record", (a.deadline_template_id for a in rows if a.deadline_template_id))
    reading.expect("order_nr", (o for a in rows for o in art.use_up_orders(versions.of(db, a.object_id))))


def by_object_id(db: Session, object_id: int) -> Optional[Article]:
    """Der Artikel zu einer Nummer – oder ``None`` (im Lesedurchgang alle erwarteten zusammen)."""
    return reading.one("thing", "article", object_id, lambda ids: {
        a.object_id: a for a in db.query(Article).filter(Article.object_id.in_(ids))})


def create(db: Session, actor: UserProfile, name: Any) -> Article:
    """Einen Artikel anlegen – noch ohne Fassung (die erste gibt ``release`` frei)."""
    found = Article(object_id=objects.next_object_id(db, "article"), name=_name(name), created_by=actor.id)
    db.add(found)
    db.flush()
    return found


def successor(db: Session, found: Article) -> Optional[Article]:
    """Der Artikel, der diesen ersetzt («ersetzt durch», R20) – abgeleitet aus dem Nachfolger."""
    def many(ids: list[int]) -> dict[int, Article]:
        rows = {a.replaces_object_id: a for a in db.query(Article).filter(Article.replaces_object_id.in_(ids))}
        reading.expect("thing", (a.object_id for a in rows.values()))      # gleich danach: wie heisst er?
        return rows
    return reading.one("thing", "successor", found.object_id, many)


def name_problem(db: Session, found: Article) -> Optional[str]:
    """Warum sich der Name nicht einfach so ändert – ab der ersten Fassung nur mit einer neuen. ↔ ``assert_name``."""
    if versions.latest(db, found.object_id) is None:
        return None
    return (f"Der Name des Artikels {objects.obj_nr(found.object_id)} gehört zur Fassung – eine neue Fassung ändert "
            "ihn.")


def assert_name(db: Session, found: Article) -> None:
    why = name_problem(db, found)
    if why:
        raise Invalid(why, field="name")


# ─── Was am Artikel ohne Fassung steht ─────────────────────────────────────────────────────────────

def _months(value: Any, field: str) -> Optional[int]:
    if value in (None, ""):
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 240:
        raise Invalid(f"«{value}» – eine ganze Zahl von 1 bis 240 (Monate).", field=field)
    return value


def _amount(value: Any, field: str) -> Optional[Decimal]:
    if value in (None, ""):
        return None
    try:
        found = number.decimal(str(value) if isinstance(value, float) else value)
    except (Invalid, ValueError):
        found = None
    if found is None or found < 0:
        raise Invalid(f"«{value}» – ein Betrag ab 0.", field=field)
    return found


def _whole(value: Any, field: str, low: int, high: int) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise Invalid(f"Eine ganze Zahl von {low} bis {high}.", field=field)
    return value


def _template(db: Session, number: Optional[int]) -> Optional[int]:
    """Die Vorlage für «Starten» – es muss sie geben (ob sie eine gültige Fassung hat, sagt das Anlegen)."""
    from ..models import Template
    if number is None:
        return None
    if db.query(Template.id).filter(Template.object_id == number).first() is None:
        raise Invalid(f"Vorlage «{objects.obj_nr(number)}» gibt es nicht.", field="deadline_template")
    return number


def update(db: Session, found: Article, fields: dict[str, Any]) -> Article:
    """Name (nur vor der ersten Fassung) und was ohne Fassung am Artikel steht."""
    if "name" in fields:
        assert_name(db, found)
        found.name = _name(fields["name"])
    if "min_stock" in fields:
        found.min_stock = _amount(fields["min_stock"], "min_stock")
    for key in ("check_months", "warranty_months"):
        if key in fields:
            setattr(found, key, _months(fields[key], key))
    if "check_meter" in fields:
        found.check_meter = _whole(fields["check_meter"], "check_meter", 1, 1_000_000)
    if "deadline_lead_days" in fields:
        found.deadline_lead_days = _whole(fields["deadline_lead_days"], "deadline_lead_days", 0, 365)
    if "deadline_template" in fields:
        found.deadline_template_id = _template(db, fields["deadline_template"])
    db.flush()
    return found


# ─── Fassungen und ihr Zustand ─────────────────────────────────────────────────────────────────────

def states(db: Session, found: Article, rows: Optional[list[Version]] = None) -> dict[int, art.State]:
    """Der Zustand jeder Fassung (gültig · wartet · aufbrauchen · gesperrt · nie gültig) – abgeleitet."""
    rows = rows if rows is not None else versions.of(db, found.object_id)
    done = versions.confirmations(db, found.object_id)
    seen = [art.Seen(v.id, v.n, dict(v.content), v.id in done) for v in rows]
    from . import pieces
    return art.states(objects.obj_nr(found.object_id), seen, clock.today(),
                      pieces.free_by_version(db, found.object_id), _finished(db, art.use_up_orders(seen)))


def _finished(db: Session, order_ids: set[int]) -> set[int]:
    """Welche dieser Aufträge fertig sind (R44, abgeleitet aus den Schritten) – nur für «aufbrauchen bis Auftrag»."""
    if not order_ids:
        return set()
    from ..models.process import Order
    from . import steps

    def many(ids: list[int]) -> dict[int, bool]:
        rows = db.query(Order).filter(Order.object_id.in_(ids)).all()
        reading.expect("order", (o.id for o in rows))
        return {o.object_id: steps.finished(db, o) for o in rows}
    return {nr for nr, done in reading.each("order_nr", "finished", order_ids, many).items() if done}


def use_up_order_problem(db: Session, change: art.Change) -> Optional[tuple[str, str]]:
    """►► **Taugt der Auftrag für «aufbrauchen bis Auftrag … fertig ist»?** (E10b, U27) – es gibt ihn, und er ist
    noch nicht fertig; sonst (Feld, Satz). ◄◄"""
    if change.use_up_order is None or change.previous != "use_up":
        return None
    from ..models.process import Order
    from . import steps
    nr = objects.obj_nr(change.use_up_order)
    order = db.query(Order).filter(Order.object_id == change.use_up_order).one_or_none()
    if order is None:
        return "use_up_order", f"Einen Auftrag {nr} gibt es nicht."
    if steps.finished(db, order):
        return "use_up_order", (f"Auftrag {nr} ist schon fertig – einen laufenden wählen, oder ohne Auftrag "
                                "aufbrauchen.")
    return None


def assert_use_up_order(db: Session, change: art.Change) -> None:
    """Dieselbe Regel als Tor."""
    if (why := use_up_order_problem(db, change)) is not None:
        raise Invalid(why[1], field=why[0])


def valid(db: Session, found: Article) -> Optional[Version]:
    """Die Fassung, die jetzt gilt – oder ``None`` (noch keine, oder die erste wartet)."""
    rows = versions.of(db, found.object_id)
    st = states(db, found, rows)
    return next((v for v in rows if st[v.n].state == "valid"), None)


def draft(db: Session, found: Article) -> dict[str, Any]:
    """Wovon der nächste Entwurf ausgeht: der Inhalt der jüngsten Fassung, sonst der leere."""
    last = versions.latest(db, found.object_id)
    return art.spec_of(dict(last.content)) if last is not None else art.empty()


@dataclass(frozen=True)
class Check:
    """Was «Fassung freigeben» mit diesem Entwurf täte – gerechnet, nichts gespeichert."""

    gaps: list[tuple[str, str]]
    diff: list[dict[str, Any]]
    asks_change: bool              # ab der zweiten Fassung: die Frage R20
    new_number: bool               # «Nein»/«Unsicher» → neuer Artikel
    needs_second: bool             # T9
    stale: list[int]               # Unterlagen, die beim neuen 3D-Modell «gilt weiter» brauchen
    problem: Optional[str]
    problem_field: Optional[str]
    recall: Optional[str] = None   # was die Sperre der bisherigen Fassung zurückruft


def replaced_problem(db: Session, found: Article) -> Optional[str]:
    """Ein ersetzter Artikel ändert sich nicht mehr – der Nachfolger tut es."""
    nxt = successor(db, found)
    if nxt is None:
        return None
    return (f"Artikel {objects.obj_nr(found.object_id)} ist ersetzt durch {objects.obj_nr(nxt.object_id)} – "
            "dort geht es weiter.")


def check(db: Session, viewer: UserProfile, found: Article, content: Any, reason: Any,
          change: art.Change) -> Check:
    """►► **Prüfen vor dem Freigeben** – Lücken, Vergleich zur jüngsten Fassung, die Frage R20, ob eine zweite
    Person nötig ist, und der erste Satz, der die Freigabe anhält. Dieselben Regeln wie ``release``. ◄◄"""
    from ..domain import policy
    clean = art.clean(content)
    last = versions.latest(db, found.object_id)
    asks = last is not None
    ch = change if asks else None
    before = dict(last.content) if last else None
    gaps = art.gaps(clean) + (art.stale_gaps(clean, before, change) + art.change_gaps(change, clock.today())
                              if asks else [])
    second = asks and not art.needs_new_number(change) and art.needs_second(
        change, (last.content or {}).get("safety") if last else None, clean.get("safety"))
    why = (policy.problem(viewer, "version.release") or replaced_problem(db, found))
    field = None
    if why is None:
        field, why = _papers_problem(db, viewer, clean, last) or (None, None)
    if why is None:
        found_why = art.release_problem(clean, reason, ch, clock.today(), before)
        why, field = (str(found_why), found_why.field) if found_why else (None, None)
    if why is None and ch is not None and not art.needs_new_number(change):
        field, why = use_up_order_problem(db, change) or (None, None)
    from . import recall
    called = recall.would(db, found.object_id) if asks and change.previous == "blocked" and not art.needs_new_number(change) else None
    return Check(recall=called, gaps=gaps, diff=art.diff(art.spec_of(before) if before else None, clean),
                 asks_change=asks, new_number=asks and art.needs_new_number(change),
                 needs_second=bool(second), stale=art.stale(clean, before), problem=why, problem_field=field)


def _wrong_kind(role: str, doc: Document) -> Optional[str]:
    """Passt die Sorte der Datei zu ihrer Rolle? – am Inhalt erkannt (``file_text.sniff``), nicht am Namen."""
    from ..domain import file_text
    if role == "step" and doc.mime != file_text.step.MIME:
        return "ist keine STEP-Datei. Das 3D-Modell als STEP (AP242, mit Massen) ausgeben."
    if role == "drawing" and doc.mime != "application/pdf":
        return "ist kein PDF. Eine Zeichnung als PDF ablegen."
    if role == "cut" and doc.mime != file_text.DXF:
        return "ist kein DXF. Einen Zuschnitt als DXF ablegen."
    return None


def _papers_problem(db: Session, actor: UserProfile, content: dict[str, Any], last: Optional[Version]
                    ) -> Optional[tuple[str, str]]:
    """►► **Taugt jede Unterlage dieses Entwurfs?** (Feld, Satz) – sonst ``None``. ↔ ``_assert_papers``. ◄◄ Was schon in
    derselben Rolle an der jüngsten Fassung steht, bleibt gültig: sonst käme an einem alten Artikel niemand mehr weiter."""
    before = dict(last.content) if last is not None else {}
    known = {("step", before.get("step"))} | {(f["role"], f["doc"]) for f in art.files(before)}
    wanted = [("content.step", "step", content["step"])] if content.get("step") is not None else []
    wanted += [(f"content.files.{i}.doc", f["role"], f["doc"]) for i, f in enumerate(art.files(content))]
    found = {d.object_id: d for d in documents.hold(db, (nr for _, _, nr in wanted))} if wanted else {}
    refs = documents.refs_of(db, (d.id for d in found.values()))
    closed = access.closed(db, found.values())
    for field, role, nr in wanted:
        doc, word = found.get(nr), f"Das Dokument {objects.obj_nr(nr)}"
        old = (role, nr) in known
        if doc is None or not (old or access.may(actor, refs[doc.id], viewers=doc.viewers)):
            return field, f"{word} gibt es nicht."
        if doc.deleted_at is not None:
            return field, f"{word} ist gelöscht."
        if old:
            continue
        if doc.id in closed:
            return field, f"{word} ist vertraulich. Die Unterlagen eines Artikels muss jedes Personal öffnen können."
        if (why := _wrong_kind(role, doc)) is not None:
            return field, f"{word} {why}"
    return None


def _assert_papers(db: Session, actor: UserProfile, content: dict[str, Any], last: Optional[Version]) -> None:
    if (why := _papers_problem(db, actor, content, last)) is not None:
        raise Invalid(why[1], field=why[0])


def _kept(change: art.Change, content: dict[str, Any], last: Optional[Version]) -> art.Change:
    """«Gilt weiter» hält nur fest, was wirklich gefragt war."""
    asked = art.stale(content, dict(last.content) if last is not None else None)
    return replace(change, kept=tuple(nr for nr in asked if nr in change.kept))


def release(db: Session, actor: UserProfile, found: Article, content: Any, reason: Any, name: Any,
            change: art.Change) -> tuple[Article, Version]:
    """►►► **Die nächste Fassung freigeben** – oder, bei «Nein»/«Unsicher», einen neuen Artikel mit Fassung -1. ◄◄◄
    Tor T1 (Lücken des Inhalts und des Wechsels, Grund), R23 (Recht), R3 (unter Sperre). Gibt den Artikel zurück, an
    dem die Fassung steht. Committet nicht; Onshape erst nach dem Speichern."""
    if (why := replaced_problem(db, found)) is not None:
        raise Conflict(why, code="replaced")
    clean = art.clean(content)
    given = _name(str(name or "").strip() or name_of(db, found))
    today = clock.today()
    last = versions.latest(db, found.object_id)
    _assert_papers(db, actor, clean, last)
    if last is not None and art.needs_new_number(change):
        art.assert_release(clean, reason, change, today, dict(last.content))
        return _replace(db, actor, found, clean, reason, given, change)

    def build(top: Optional[Version]) -> dict[str, Any]:
        ch = change if top is not None else None
        art.assert_release(clean, reason, ch, today, dict(top.content) if top is not None else None)
        if top is None:
            return clean
        assert_use_up_order(db, change)
        art.assert_changed(clean, given, dict(top.content), top.name, top.n)
        second = art.needs_second(change, (top.content or {}).get("safety"), clean.get("safety"))
        return {**clean, "change": art.frozen_change(_kept(change, clean, top), second)}
    version = versions.append(db, actor, found.object_id, given, reason, build)
    found.name = None
    _after_release(db, found, version)
    return found, version


def _replace(db: Session, actor: UserProfile, old: Article, clean: dict[str, Any], reason: Any, name: str,
             change: art.Change) -> tuple[Article, Version]:
    """«Nicht austauschbar» → ein neuer Artikel, der den alten ersetzt (R20); seine Fassung -1 trägt den Grund."""
    new = Article(object_id=objects.next_object_id(db, "article"), name=None, created_by=actor.id,
                  replaces_object_id=old.object_id, min_stock=old.min_stock, check_months=old.check_months,
                  check_meter=old.check_meter, deadline_template_id=old.deadline_template_id,
                  deadline_lead_days=old.deadline_lead_days,
                  warranty_months=old.warranty_months)
    db.add(new)
    db.flush()
    frozen = {**clean, "change": art.frozen_change(_kept(change, clean, versions.latest(db, old.object_id)), False)}
    version = versions.append(db, actor, new.object_id, name, reason, lambda top: frozen)
    _after_release(db, new, version)
    return new, version


def _after_release(db: Session, found: Article, version: Version) -> None:
    """Jede Unterlage ins Feld der Fassung (eingefroren); die Nummer nach dem Speichern ans Teil in Onshape."""
    if (step := version.content.get("step")) is not None:
        documents.set_field(db, document_object_id=step, object_id=found.object_id,
                            part=step_part(version.n), field=STEP_FIELD)
    for f in art.files(version.content):
        documents.set_field(db, document_object_id=f["doc"], object_id=found.object_id,
                            part=file_part(version.n, f["doc"]), field=FILE_FIELD)
    link = version.content.get("onshape")
    if not link:
        return
    nr, n, url, part = objects.obj_nr(found.object_id), version.n, link["url"], link["part"]
    if not onshape.configured():
        log.event(db, ONSHAPE_FAILED, found.object_id, {"number": nr, "n": n, "reason": NOT_CONFIGURED})
        return
    outside.after(db, lambda: _note(found.object_id, *_write_number(nr, n, url, part)))


ONSHAPE_DONE, ONSHAPE_FAILED = "article.onshape", "article.onshape_failed"
NOT_CONFIGURED = "Onshape ist hier nicht eingerichtet (API-Schlüssel fehlt)."


def _write_number(nr: str, n: int, url: str, part: str) -> tuple[str, dict[str, Any]]:
    """Die Artikelnummer ans Teil in Onshape – das Ereignis, das sagt, wie es ausging (nie eine Ausnahme)."""
    try:
        onshape.write_number(url, part, nr)
        return ONSHAPE_DONE, {"number": nr, "n": n}
    except Exception as e:   # noqa: BLE001 – jeder Fehlschlag wird gemeldet, die Freigabe gilt
        report.warn("Onshape: Artikelnummer nicht geschrieben", article=nr, reason=str(e)[:200])
        return ONSHAPE_FAILED, {"number": nr, "n": n, "reason": str(e)[:200]}


def onshape_states(db: Session, found: Article) -> dict[int, tuple[str, str]]:
    """►► **Was mit der Nummer in Onshape geschah** – je Fassung das jüngste Ereignis: (``written`` · ``failed``,
    Satz). Abgeleitet aus dem Log, nie gespeichert. ◄◄"""
    rows = reading.one("thing", "onshape", found.object_id, lambda ids: reading.grouped(
        db.query(Log.object_id, Log.event, Log.payload)
        .filter(Log.object_id.in_(ids), Log.event.in_((ONSHAPE_DONE, ONSHAPE_FAILED))).order_by(Log.id), "object_id")) or []
    out: dict[int, tuple[str, str]] = {}
    for _, event, payload in rows:
        n = (payload or {}).get("n")
        if not isinstance(n, int):
            continue
        out[n] = (("written", f"Nummer {payload.get('number')} steht in Onshape am Teil.") if event == ONSHAPE_DONE
                  else ("failed", "Nummer nicht in Onshape geschrieben: " + str(payload.get("reason") or "")))
    return out


def rewrite_problem(db: Session, found: Article, n: int, *, version: Optional[Version] = None,
                    state: Optional[str] = None, sent: Optional[str] = None) -> Optional[str]:
    """Warum die Nummer der Fassung ``n`` nicht (noch einmal) nach Onshape geht – ``None`` = sie kann.
    ↔ ``rewrite``. Nur die gültige Fassung: eine ältere schriebe eine überholte Nummer ans Teil. Wer Fassung, Zustand
    und Onshape-Stand schon gelesen hat (die Ansicht), gibt sie mit."""
    nr = objects.version_nr(found.object_id, n)
    version = version or versions.by_n(db, found.object_id, n)
    if version is None or not version.content.get("onshape"):
        return f"Fassung {nr} hat kein Teil aus Onshape."
    if (state or states(db, found).get(n, art.State("")).state) != "valid":
        return f"Nur die gültige Fassung schreibt ihre Nummer nach Onshape – {nr} gilt nicht."
    if (sent if sent is not None else onshape_states(db, found).get(n, ("", ""))[0]) == "written":
        return f"Die Nummer der Fassung {nr} steht schon in Onshape."
    if not onshape.configured():
        return NOT_CONFIGURED
    return None


def rewrite(db: Session, actor: UserProfile, found: Article, n: int) -> None:
    """►► **«Noch einmal nach Onshape»** – die Nummer der gültigen Fassung jetzt ans Teil; das Ereignis sagt, wie
    es ausging (auch ein Fehlschlag ist eine Antwort, keine Abweisung). ◄◄"""
    from ..domain import policy
    policy.require(actor, "version.release")
    why = rewrite_problem(db, found, n)
    if why:
        raise Conflict(why, code="onshape")
    outside.now("die Nummer nach Onshape schreiben")
    link = versions.by_n(db, found.object_id, n).content["onshape"]
    what, payload = _write_number(objects.obj_nr(found.object_id), n, link["url"], link["part"])
    log.event(db, what, found.object_id, payload)


def tags_in_use(db: Session, q: str, limit: int = 30) -> list[str]:
    """►► **Merkmale, die Artikel schon tragen** – je Merkmal einmal, die häufigsten zuerst, mit ``q`` im Wort.
    So schreibt man «S355» überall gleich. Gelesen aus der jüngsten Fassung jedes Artikels. ◄◄"""
    from sqlalchemy import text
    rows = db.execute(text(
        "SELECT tag, count(*) AS c FROM ("
        " SELECT DISTINCT ON (v.thing_object_id) v.content->'spec' AS spec FROM versions v"
        " JOIN articles a ON a.object_id = v.thing_object_id ORDER BY v.thing_object_id, v.n DESC) last,"
        " jsonb_array_elements_text(CASE WHEN jsonb_typeof(last.spec) = 'array' THEN last.spec ELSE '[]' END) AS tag"
        " WHERE tag ILIKE :q GROUP BY tag ORDER BY c DESC, tag LIMIT :limit"),
        {"q": f"%{q.strip()}%", "limit": limit}).all()
    return [tag for tag, _ in rows]


def _note(object_id: int, what: str, payload: dict[str, Any]) -> None:
    """Das Ereignis zu Onshape in eigener Sitzung – die Anfrage ist schon gespeichert."""
    from ..core.actor import system_session
    from . import log
    db = system_session()
    try:
        log.event(db, what, object_id, payload)
        db.commit()
    finally:
        db.close()


def confirm(db: Session, actor: UserProfile, found: Article, n: int) -> Version:
    """►► **Die zweite Person bestätigt Fassung ``n``** (R22, T9) – nur eine wartende, nie wer sie freigab. ◄◄"""
    from ..core import locks
    from ..domain import policy
    policy.require(actor, "version.release")
    locks.xact(db, locks.VERSION, found.object_id)
    version = versions.by_n(db, found.object_id, n)
    if version is None:
        raise NotFound(f"Fassung {objects.version_nr(found.object_id, n)} gibt es nicht.")
    st = states(db, found).get(n)
    why = art.confirm_problem(objects.version_nr(found.object_id, n), st.state if st else None,
                              version.released_by == actor.id)
    if why:
        raise Conflict(why, code="gate_T9")
    db.add(VersionConfirmation(version_id=version.id, confirmed_by=actor.id))
    db.flush()
    return version


# ─── Onshape: der STEP-Abzug wird ein Dokument ─────────────────────────────────────────────────────

def fetch_step(db: Session, actor: UserProfile, found: Article, url: str, version: str, part: str,
               name: Optional[str]) -> Document:
    """►► **STEP holen** – die Datei des Teils aus einer Version in Onshape als Dokument «3D-Modell» am Artikel. ◄◄
    Dieselbe Datei ist dasselbe Dokument (Regel 1). Gilt erst mit der Freigabe als Abzug der Fassung."""
    from ..domain import step as stepfile
    outside.now("ein Teil aus Onshape holen")
    raw = onshape.step(url, version, part)
    label = str(name or "").strip()[:150] or f"Teil {part}"
    doc, _ = documents.file(db, raw=raw, filename=f"{label}.step", mime=stepfile.MIME, art=STEP_ART,
                            name=label, source="onshape", refs=[documents.RefIn(object_id=found.object_id)],
                            actor=actor)
    return doc


def _where(db: Session, doc: Document) -> Optional[str]:
    """Die jüngste Artikel-Fassung, zu der das Dokument gehört – «das 3D-Modell der Fassung 100000245-2»."""
    hit = db.query(DocumentRef.object_id, DocumentRef.part, DocumentRef.field).filter(
        DocumentRef.document_id == doc.id, DocumentRef.field.in_((STEP_FIELD, FILE_FIELD)),
        DocumentRef.is_active.is_(True)).order_by(DocumentRef.id.desc()).first()
    if hit is None:
        return None
    n = int((hit.part or "").split(":")[-1].split("-")[0])
    return ("das 3D-Modell" if hit.field == STEP_FIELD else "eine Unterlage") + (
        f" der Fassung {objects.version_nr(hit.object_id, n)}")


def frozen(db: Session, doc: Document) -> Optional[str]:
    """Eine Unterlage einer freigegebenen Fassung lässt sich nie ablösen und nie löschen (§5.5)."""
    at = _where(db, doc)
    return at and f"Das ist {at}. Es bleibt, wie es ist. Etwas Neues kommt mit einer neuen Fassung."


documents.FROZEN.append(frozen)


def lock_problem(db: Session, doc: Document) -> Optional[str]:
    """Warum ``doc`` nicht vertraulich werden kann – in der Halle muss es jedes Personal öffnen können."""
    at = _where(db, doc)
    return at and f"Das ist {at}. Jedes Personal muss es öffnen können."


def _replacing(db: Session, old: Document, new: Document, actor: UserProfile) -> None:
    """Wer ein vertrauliches Dokument ablöst, erbt sein Schloss – eine Unterlage einer Fassung nie."""
    if access.closed(db, [old]) and (why := lock_problem(db, new)) is not None:
        raise Conflict(why, field="replaces")


documents.ON_REPLACE.append(_replacing)


# ─── Das Etikett (§5.5): QR, gross «Nr-n», Name – 62 × 29 mm ──────────────────────────────────────

def label_html(db: Session, found: Article, n: Optional[int]) -> str:
    """►► **Das Etikett einer Fassung** als Seite 62 × 29 mm – gedruckt über den Browser (Etikettendrucker). ◄◄
    Der QR trägt «<Nummer>-<n>» (die Suche öffnet damit den Artikel); ohne ``n`` die gültige Fassung."""
    from . import qrbill
    rows = versions.of(db, found.object_id)
    if n is None:
        current = valid(db, found)
        n = current.n if current is not None else None
    version = next((v for v in rows if v.n == n), None)
    if version is None:
        raise Invalid(f"Artikel {objects.obj_nr(found.object_id)} hat keine Fassung {n or ''} – zuerst freigeben.",
                      field="n")
    nr = objects.version_nr(found.object_id, version.n)
    qr = qrbill.plain_svg(nr)
    return (
        '<!DOCTYPE html><html lang="de-CH"><head><meta charset="utf-8"><title>' + html.escape(nr) + '</title>'
        '<style>@page{size:62mm 29mm;margin:0}html,body{margin:0;padding:0}'
        'body{width:62mm;height:29mm;display:flex;align-items:center;gap:2mm;padding:1.5mm;box-sizing:border-box;'
        'font-family:Inter,Arial,sans-serif;color:#000}'
        '.q{width:26mm;height:26mm;flex:none}.t{min-width:0;flex:1}'
        '.n{font-weight:700;font-size:13pt;line-height:1.1;font-variant-numeric:tabular-nums;white-space:nowrap}'
        '.m{font-size:7.5pt;line-height:1.2;margin-top:1mm;overflow:hidden;display:-webkit-box;'
        '-webkit-line-clamp:3;-webkit-box-orient:vertical}</style></head><body>'
        f'<div class="q">{qr}</div><div class="t"><div class="n">{html.escape(nr)}</div>'
        f'<div class="m">{html.escape(version.name)}</div></div></body></html>')
