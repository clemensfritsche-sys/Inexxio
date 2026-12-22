"""►►► **Die Fähigkeit mit Nachweis – EINE Stelle** (Neubau E13; Zielbild R47; Inhaber 21.12.2026: «an der
Fähigkeit»). ◄◄◄

An einer eigenen Gesellschaft legt der Admin fest, welche Fähigkeit einen Nachweis braucht und welche Art von
Dokument ihn trägt (``company_settings.proof_skills``: ``[{skill, art}]`` – etwa «Schweissen» ↔
«Schweisszeugnis»). **Gültig an Tag d** ist eine solche Fähigkeit für eine Person, die sie hat, wenn an ihr ein
Dokument dieser Art hängt (Referenz an der Person), nicht gelöscht, freigegeben am oder vor d, «gültig bis» ≥ d.
Eine Fähigkeit ohne Eintrag gilt, wie bisher, immer.

* **Keine Aufgabe ohne Nachweis** (``unfit``): wem heute jede Fähigkeit eines Schritts fehlt, dem wird seine
  Aufgabe nicht angeboten (``tasks.Task.not_for``).
* **Ein Befund** (``findings``): wer einen Schritt trotzdem erledigte oder einen Prüfpunkt beantwortete, dem an
  diesem Tag jede Fähigkeit des Schritts fehlte – der Schluss hält (T6), bis eine Person mit gültigem Nachweis
  (nie, wer es machte) oder der Admin bestätigt (``confirm``: Abweichung ``proof``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from ..core import clock, reading
from ..domain import competences as comp
from ..domain import policy
from ..domain.errors import Conflict, Invalid, NotFound
from ..models import CompanySettings, Document, DocumentRef, Order, OrderDeviation, UserProfile
from . import sites

#: Höchstens so viele Einträge je Gesellschaft; die Art eines Dokuments höchstens so lang.
RULES_MAX, ART_MAX = 20, 80


def rules_of(firm: Optional[CompanySettings]) -> dict[str, str]:
    """Die Fähigkeiten mit Nachweis einer Gesellschaft – Fähigkeit → Art des Dokuments."""
    rows = (firm.proof_skills if firm is not None else None) or []
    return {r["skill"]: r["art"] for r in rows if isinstance(r, dict) and r.get("skill") and r.get("art")}


def _rules_at(firm: Optional[CompanySettings], at: datetime) -> dict[str, str]:
    """Die Fähigkeiten mit Nachweis, wie sie zu diesem Zeitpunkt schon galten (``since``; ohne ihn: seit je)."""
    rows = (firm.proof_skills if firm is not None else None) or []
    since = {r["skill"]: r.get("since") for r in rows if isinstance(r, dict) and r.get("skill")}
    return {s: art for s, art in rules_of(firm).items()
            if not since[s] or datetime.fromisoformat(since[s]) <= at}


def clean_rules(raw: Any) -> list[dict[str, str]]:
    """►► Die Einträge aus einer Eingabe – je Fähigkeit höchstens einer, die Fähigkeit aus der Liste, die Art frei;
    abgewiesen am Feld ``rules.<i>.<feld>``. ◄◄"""
    if not isinstance(raw, list) or len(raw) > RULES_MAX:
        raise Invalid(f"Die Nachweise sind eine Liste von höchstens {RULES_MAX} Einträgen.", field="rules")
    out: list[dict[str, str]] = []
    for i, r in enumerate(raw):
        skill = str((r or {}).get("skill") or "").strip()
        art = " ".join(str((r or {}).get("art") or "").split())
        if skill not in comp.COMPETENCES:
            raise Invalid(f"«{skill}» ist keine Fähigkeit. Möglich: {', '.join(comp.COMPETENCES)}.",
                          field=f"rules.{i}.skill")
        if any(o["skill"] == skill for o in out):
            raise Invalid(f"«{skill}» steht schon da – je Fähigkeit ein Nachweis.", field=f"rules.{i}.skill")
        if not art or len(art) > ART_MAX:
            raise Invalid(f"Welche Art von Dokument ist der Nachweis? Höchstens {ART_MAX} Zeichen.",
                          field=f"rules.{i}.art")
        out.append({"skill": skill, "art": art})
    return out


def set_rules(db: Session, actor: UserProfile, company: int, raw: Any) -> CompanySettings:
    """►► **Welche Fähigkeit einen Nachweis braucht** – nur der Admin, an einer eigenen Gesellschaft. ◄◄
    Ein neuer oder geänderter Eintrag gilt ab jetzt (``since``) – was davor gemacht wurde, wird kein Befund."""
    policy.require(actor, "company.own")
    firm = sites.require_own(db, company)
    now = clock.utcnow().isoformat()
    have = {(r.get("skill"), r.get("art")): r for r in firm.proof_skills or [] if isinstance(r, dict)}
    firm.proof_skills = [have.get((r["skill"], r["art"])) or {**r, "since": now} for r in clean_rules(raw)]
    db.flush()
    return firm


@dataclass(frozen=True)
class Proof:
    """Ein Nachweis an einer Person: Art, ab wann (freigegeben), bis wann."""

    art: str
    since: date
    until: date


def proofs_of(db: Session, person_object_ids: Iterable[int], arts: Iterable[str]) -> dict[int, list[Proof]]:
    """Die Nachweise je Person – eine Abfrage für alle."""
    ids, kinds = list(set(person_object_ids)), list(set(arts))
    out: dict[int, list[Proof]] = {i: [] for i in ids}
    if not ids or not kinds:
        return out
    rows = (db.query(DocumentRef.object_id, Document.art, Document.created_at, Document.valid_until)
            .join(Document, Document.id == DocumentRef.document_id)
            .filter(DocumentRef.object_id.in_(ids), DocumentRef.is_active.is_(True), Document.deleted_at.is_(None),
                    Document.art.in_(kinds), Document.valid_until.isnot(None)).all())
    for oid, art, at, until in rows:
        out[oid].append(Proof(art, clock.local_day(at), until))
    return out


def valid_skills(person: UserProfile, rules: dict[str, str], proofs: list[Proof], day: date) -> set[str]:
    """►► **Welche Fähigkeiten einer Person an Tag d gelten** – die ohne Nachweis immer, die mit nur mit einem
    gültigen Dokument der Art. ◄◄"""
    out: set[str] = set()
    for skill in person.competences or []:
        art = rules.get(skill)
        if art is None or any(p.art == art and p.since <= day <= p.until for p in proofs):
            out.add(skill)
    return out


def _firm(db: Session, order: Order) -> Optional[CompanySettings]:
    nr = order.company_object_id
    return reading.cached(("firm", nr), lambda: sites.by_object_id(db, nr))


def unfit(db: Session, order: Order, skills: tuple[str, ...], staff: list[UserProfile]) -> tuple[int, ...]:
    """►► **Wem die Aufgabe eines Schritts heute nicht angeboten wird** – wer eine Fähigkeit des Schritts nur ohne
    gültigen Nachweis hat (und keine andere gültige). ◄◄ Objektnummern."""
    rules = rules_of(_firm(db, order))
    if not rules or not any(s in rules for s in skills):
        return ()
    today = clock.today()
    arts = tuple(sorted(set(rules.values())))
    ids = tuple(p.object_id for p in staff)
    proofs = reading.cached(("proofs", ids, arts), lambda: proofs_of(db, ids, arts))
    return tuple(p.object_id for p in staff
                 if set(p.competences or []) & set(skills)
                 and not valid_skills(p, rules, proofs[p.object_id], today) & set(skills))


@dataclass(frozen=True)
class Finding:
    """Ein Befund ohne Nachweis: an einem «erledigt» (``fact``), wer es tat, am Schritt ``step``."""

    fact: int
    step: int
    piece: Optional[int]
    by: int
    what: str


def findings(db: Session, order: Order, got: Any) -> list[Finding]:
    """►►► **Die Befunde ohne Nachweis** (R47) – je «erledigt» und je Antwort, deren Person an jenem Tag keine
    Fähigkeit des Schritts gültig hatte, solange keine Abweichung ``proof`` sie bestätigt. ◄◄◄ Nur Schritte, von
    deren Fähigkeiten eine einen Nachweis brauchte, als es geschah."""
    firm = _firm(db, order)
    every = rules_of(firm)
    if not every:
        return []
    from . import steps as svc
    from ..domain import steps as ds
    resolved = {d.fact_id for d in got.devs if d.kind == "proof"}
    live = {f.id: f for f in got.facts if f.id in {x.id for x in ds.live(svc._as_facts(got.facts))}}
    acts: list[tuple[int, int, Any]] = [(f.id, f.created_by, f.created_at) for f in live.values() if f.kind == ds.DONE]
    acts += [(a.fact_id, a.created_by, a.created_at) for a in got.answers if a.fact_id in live]
    by = {b for _, b, _ in acts if b}
    reading.expect("user", by)
    people = {i: p for i in by if (p := reading.one("user", "row", i, lambda ids: {
        u.id: u for u in db.query(UserProfile).filter(UserProfile.id.in_(ids))}))}
    proofs = proofs_of(db, [p.object_id for p in people.values()], every.values())
    out: list[Finding] = []
    for fact_id, by, at in acts:
        f = live[fact_id]
        skills = set(got.steps[f.step - 1].get("who") or []) if 1 <= f.step <= len(got.steps) else set()
        person, rules = people.get(by), _rules_at(firm, at)
        if fact_id in resolved or person is None or not skills & set(rules):
            continue
        if not valid_skills(person, rules, proofs[person.object_id], clock.local_day(at)) & skills:
            if not any(x.fact == fact_id and x.by == by for x in out):
                out.append(Finding(fact_id, f.step, f.piece_id, by, str(got.steps[f.step - 1].get("what") or "")))
    return out


def unit_problem(found: list[Finding], unit: Optional[int], names: dict[int, str]) -> Optional[str]:
    """Der Satz für T6 – der erste Befund ohne Nachweis an dieser Einheit."""
    hit = next((f for f in found if f.piece == unit), None)
    if hit is None:
        return None
    return (f"«{hit.what}» hat {names.get(hit.by, 'jemand')} ohne gültigen Nachweis gemacht – eine Person mit "
            "Nachweis oder der Admin bestätigt es zuerst.")


def confirm(db: Session, actor: UserProfile, order: Order, fact_id: int, reason: Any) -> OrderDeviation:
    """►► **«Ohne Nachweis gemacht – geprüft»** (R47): eine Person mit gültigem Nachweis einer Fähigkeit des Schritts
    – nie, wer es machte – oder der Admin bestätigt den Befund mit Grund; genau einmal. ◄◄"""
    from ..core import locks
    from . import steps as svc
    locks.xact(db, locks.STEP, order.object_id)
    got = svc.load(db, order)
    hit = [f for f in findings(db, order, got) if f.fact == fact_id]
    if not hit:
        raise NotFound("Diesen Befund ohne Nachweis gibt es nicht (mehr).", field="fact")
    why = str(reason or "").strip()
    if not why or len(why) > 500:
        raise Invalid("Mit Grund – höchstens 500 Zeichen.", field="reason")
    if any(f.by == actor.id for f in hit):
        raise Conflict("Nie bestätigt, wer es machte – das tut jemand anderes.", code="proof", field="fact")
    if not policy.is_admin(actor):
        rules = rules_of(_firm(db, order))
        skills = set(got.steps[hit[0].step - 1].get("who") or [])
        mine = valid_skills(actor, rules, proofs_of(db, [actor.object_id], rules.values())[actor.object_id],
                            clock.today())
        if not mine & skills & set(rules):
            raise Conflict("Bestätigen kann, wer einen gültigen Nachweis einer Fähigkeit des Schritts hat – oder der "
                           "Admin.", code="proof", field="fact")
    row = OrderDeviation(order_id=order.id, kind="proof", step=hit[0].step, piece_id=hit[0].piece, fact_id=fact_id,
                         reason=why, created_by=actor.id)
    db.add(row)
    db.flush()
    return row
