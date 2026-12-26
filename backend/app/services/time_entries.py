"""►►► **Die EINE Schreibstelle der Zeiterfassung** (``record``, wie ``process._pass``). ◄◄◄

Jeder Stempel, jede Absenz, jede Buchung und jede Rücknahme geht hier durch: die Person wird gesperrt
(``locks.person``), die Regel geprüft (``entry_problem`` ↔ ``assert_entry``), dann **ein** neuer
Eintrag geschrieben – nur eine Pause schreibt zwei («Gehen» und «Kommen», ``_pause``), zusammen
geprüft und zusammen geschrieben. Geändert oder gelöscht wird nie – das verbietet zusätzlich ein Trigger in der
Datenbank (``domain/log.append_only_sql``). Die Vorschau (``preview``) prüft mit derselben Regel und
rechnet die Wirkung, ohne zu schreiben und ohne das geteilte Buch zu verändern.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from ..core import clock as _clock
from ..core import locks
from ..domain import policy
from ..domain import timekeeping as tk
from ..domain.errors import Conflict, Forbidden, Invalid, NotFound, Rejected
from ..models import TimeEntry, UserProfile
from .time_book import (Book, absence_minutes, absence_on, absences, around, clock, contract_on,
                        exists, instant, is_workday, load, may_see, pair, proof_due, reaches, running,
                        sequence_problem, soll, stamp_closed, trial, wage_contract, workdays_in)
from .time_ledger import ledger, planned_comp, runs, vacation_until


# ─── Die eine Schreibstelle ─────────────────────────────────────────────────────────

def _no_contract(d: date) -> Rejected:
    return Invalid(f"Am {_clock.day(d)} besteht kein Vertrag – Eintritt und Austritt pflegt die Administration.")


def _locked(book: Book, actor: UserProfile, d: date) -> Rejected:
    """Der Satz zu ``stamp_closed`` – die Person verweist er an die Administration."""
    if tk.paid(d, book.paid):
        return Conflict(tk.paid_sentence(d, "ein Stempel an diesem Tag"))
    return Conflict(tk.late_sentence(d))


def _full_day(book: Book, d: date) -> Optional[Rejected]:
    a = absence_on(book, d)
    if a is not None and a.minutes is None:
        return Invalid(f"Am {_clock.day(d)} ist «{tk.ART_BY_KEY[a.art].label}» als ganzer Tag erfasst – "
                       f"zuerst die Absenz zurücknehmen, ihr Ende ändern oder sie auf Stunden "
                       f"erfassen.")
    return None


def _live_row(book: Book, rid: Optional[int], kinds: tuple[str, ...]) -> Optional[TimeEntry]:
    return next((r for r in book.live if r.id == rid and r.kind in kinds), None)


def stamp_problem(book: Book, actor: UserProfile, kind: str, at: datetime, now: datetime,
                  old: Optional[TimeEntry] = None, also: tuple[TimeEntry, ...] = ()
                  ) -> Optional[Rejected]:
    """Darf dieser Stempel so stehen? Gemeinsam für Wisch, Nachtrag, Korrektur und Pause –
    ``also``: was in derselben Handlung mit ihm geschrieben wird (die andere Hälfte der Pause)."""
    d, today = _clock.local_day(at), _clock.local_day(now)
    for day in (d,) if old is None else sorted({old.day, d}):
        if stamp_closed(book, actor, day, today):
            return _locked(book, actor, day)
    if at > now:
        return Invalid(f"Liegt in der Zukunft – jetzt ist es {clock(now)}.")
    if contract_on(book, d) is None:
        return _no_contract(d)
    # Nur ein KOMMEN kollidiert mit einem ganztägigen Absenztag – eine Nachtschicht, die am
    # Ferientag um 01:00 endet, muss «Gehen» können.
    full = _full_day(book, d) if kind == "in" else None
    if full is not None:
        return full
    stamps = [r for r in book.live if r.kind in tk.STAMPS and r is not old] + list(also)
    candidate = TimeEntry(kind=kind, at=at, day=d, id=None)
    for day in sorted({d} | ({old.day} if old is not None else set())):
        seq = sequence_problem(around(stamps + [candidate], day))
        if seq:
            return Invalid(seq)
    return None


def _stamp(book: Book, actor: UserProfile, data, now: datetime
           ) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    """Ein Stempel von Hand – nachgetragen oder korrigiert. Die Uhrzeit wird dem Tag
    zugeordnet, an dem sie Sinn ergibt: ein «Gehen» darf nach Mitternacht (Folgetag) oder,
    korrigiert, wieder davor liegen (Vortag); an der Zeitumstellung zählt die Fassung der
    doppelten Stunde, die passt. Gewählt wird die erste, die die Regel erfüllt."""
    old = None
    if data.replaces_id is not None:
        old = _live_row(book, data.replaces_id, tk.STAMPS)
        if old is None:
            return None, NotFound(f"Den Stempel «{data.replaces_id}» gibt es nicht (mehr).")
        if data.day is not None and data.day != old.day:
            return None, Invalid("Ein Stempel wechselt den Tag nicht – zurücknehmen und am "
                                     "richtigen Tag neu erfassen.")
    kind = old.kind if old is not None else data.kind
    d, minute = data.day or (old.day if old else None), tk.clock_minute(data.time)
    if d is None or minute is None:
        return None, Invalid("Uhrzeit angeben, z. B. 13:40 oder 1340.")
    if not exists(d, minute):
        return None, Invalid(f"{data.time} gibt es am {_clock.day(d)} nicht (Zeitumstellung).")
    candidates: list[datetime] = []
    for off in ((0, 1, -1) if kind == "out" else (0,)):
        x = d + timedelta(days=off)
        if exists(x, minute):
            candidates += [at for at in (instant(x, minute), instant(x, minute, 1))
                           if at not in candidates]
    if old is not None and old.at in candidates:
        return None, None                       # unverändert = keine Änderung
    first: Optional[Rejected] = None
    for at in candidates:
        problem = stamp_problem(book, actor, kind, at, now, old)
        if problem is None:
            return TimeEntry(kind=kind, day=_clock.local_day(at), at=at, source="manual",
                             replaces_id=old.id if old is not None else None), None
        first = first or problem
    return None, first


def _inside(book: Book, start: datetime, end: datetime) -> bool:
    """Liegt die Spanne ganz in einem Block «Kommen»–«Gehen» (auch einem, der noch läuft)?"""
    for b in pair([r for r in book.live if r.kind in tk.STAMPS]):
        if b.start.at < start and (end < b.end.at if b.end is not None else reaches(b.start, end)):
            return True
    return False


def _pause(book: Book, actor: UserProfile, data, now: datetime) -> tuple[list[TimeEntry], Optional[Rejected]]:
    """►►► **Eine Pause eintragen – EINE Handlung.** ◄◄◄ Von–bis am Tag wird das Paar «Gehen» @ von,
    «Kommen» @ bis, geprüft als Folge mit dem anderen (``stamp_problem`` mit ``also``): dieselben
    Regeln wie für jeden Stempel (7 Tage, Zukunft, Vertrag), ganz oder gar nicht. Eine Pause ist
    keine Eintragsart – sie ist die Lücke zwischen den beiden (``timekeeping.PAUSE``)."""
    if data.replaces_id is not None:
        return [], Invalid("Eine Pause ersetzt nichts – einen Stempel korrigiert man an seiner Zeile.",
                           field="replaces_id")
    d = data.day
    if d is None:
        return [], Invalid("Für eine Pause fehlt der Tag.", field="day")
    span: list[int] = []
    for name, raw, what in (("time", data.time, "Beginn"), ("until_time", data.until_time, "Ende")):
        minute = tk.clock_minute(raw)
        if minute is None:
            return [], Invalid(f"{what} der Pause angeben, z. B. 12:00 oder 1200.", field=name)
        if not exists(d, minute):
            return [], Invalid(f"{raw} gibt es am {_clock.day(d)} nicht (Zeitumstellung).", field=name)
        span.append(minute)
    if span[1] <= span[0]:
        return [], Invalid("Das Ende der Pause liegt nicht nach ihrem Beginn.", field="until_time")
    out = TimeEntry(kind="out", day=d, at=instant(d, span[0]), source="manual")
    back = TimeEntry(kind="in", day=d, at=instant(d, span[1]), source="manual")
    if not _inside(book, out.at, back.at):
        return [], Invalid(f"Die Pause {clock(out.at)}–{clock(back.at)} am {_clock.day(d)} liegt in "
                           f"keiner Arbeitszeit – sie gehört zwischen ein «Kommen» und sein «Gehen».",
                           field="time")
    for entry, other, name in ((out, back, "time"), (back, out, "until_time")):
        problem = stamp_problem(book, actor, entry.kind, entry.at, now, also=(other,))
        if problem is not None:
            problem.field = problem.field or name
            return [], problem
    return [out, back], None


def event_problem(art: Optional[str], day: Optional[date], event_day: Optional[date]
                  ) -> Optional[Rejected]:
    """►► **Der Unfalltag** (Lohn 2b, Soll d2b §1.2) – Pflicht bei «Unfall», nie nach dem ersten
    Tag der Absenz, bei jeder anderen Art leer. ◄◄ Ein Unfalltag weit vor der Absenz ist erlaubt
    (Rückfall, Spätfolge) – der Lohn hält dann an, er sagt warum."""
    if art != tk.ACCIDENT:
        if event_day is not None:
            return Invalid("Einen Unfalltag gibt es nur bei einer Absenz «Unfall».", field="event_day")
        return None
    if event_day is None:
        return Invalid("Der Unfalltag fehlt – der Tag, an dem der Unfall geschah.", field="event_day")
    if day is not None and event_day > day:
        return Invalid(f"Der Unfalltag liegt nach dem ersten Tag der Absenz ({_clock.day(day)}).",
                       field="event_day")
    return None


def _absence(book: Book, data, now: datetime
             ) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    art = tk.ART_BY_KEY.get(data.art or "")
    if art is None:
        return None, Invalid(f"«{data.art}» ist keine Absenzart.", field="art")
    event = event_problem(art.key, data.day, data.event_day)
    if event is not None:
        return None, event
    if data.day is None:
        return None, Invalid("Für eine Absenz fehlt der Tag.")
    d, until = data.day, data.until or data.day
    if until < d:
        return None, Invalid(f"«Bis» liegt vor dem {_clock.day(d)}.")
    if (until - d).days > 366:
        return None, Invalid("Eine Absenz dauert höchstens ein Jahr – bitte aufteilen.")
    if tk.paid(d, book.paid):
        return None, Conflict(tk.paid_sentence(d, "eine Absenz an diesem Tag"))
    if contract_on(book, d) is None:
        return None, _no_contract(d)
    if not is_workday(book, d):
        return None, Invalid(f"Der {_clock.day(d)} ist kein Arbeitstag.")
    if data.minutes is not None and data.minutes <= 0:
        return None, Invalid("Dauer als H:MM, grösser als 0:00.")
    span = _span_problem(book, data.minutes, d, until) or _comp_problem(book, art.key, d, until)
    if span is not None:
        return None, span
    return TimeEntry(kind="absence", day=d, until=until, art=art.key, minutes=data.minutes,
                     event_day=data.event_day, note=(data.note or "").strip() or None,
                     source="manual"), None


def _span_problem(book: Book, per_day: Optional[int], a: date, b: date) -> Optional[Rejected]:
    """Darf eine Absenz die Tage ``a`` bis ``b`` decken? – Vertrag, höchstens ein ganzer Tag, ein
    ganzer Tag nicht über Stempel. Gemeinsam für eine neue Absenz und ein späteres Ende."""
    stamped = {r.day for r in book.live if r.kind in tk.STAMPS}
    x = a
    while x <= b:
        if contract_on(book, x) is None:
            return _no_contract(x)
        if is_workday(book, x):
            if per_day is not None and per_day > soll(book, x):
                return Invalid(f"Mehr als ein ganzer Tag ({tk.hm(soll(book, x))} h) am {_clock.day(x)}.")
            if per_day is None and x in stamped:
                return Invalid(f"Am {_clock.day(x)} gibt es Stempel – «Stunden» wählen.")
        x += timedelta(days=1)
    return None


def _comp_problem(book: Book, art: str, a: date, b: date) -> Optional[Rejected]:
    """Kompensation nur, wo an jedem Arbeitstag von ``a`` bis ``b`` ein Stundenkonto läuft (``runs``)."""
    if tk.ART_BY_KEY[art].effect != "comp":
        return None
    for d in (a + timedelta(days=i) for i in range((b - a).days + 1)):
        if is_workday(book, d) and not runs(book, d):
            return Invalid(f"Am {_clock.day(d)} läuft kein Stundenkonto (Überstunden sind mit dem Lohn "
                           "abgegolten) – ein freier Tag braucht keinen Eintrag.", field="art")
    return None


def absence_closed(book: Book, d: date) -> bool:
    """►►► **Ist eine Absenz an diesem Tag abgeschlossen?** ◄◄◄ Nicht nach 7 Tagen, sondern wenn die
    Abrechnung, die den Tag rechnet, sich nicht mehr ändert (``pay_slips.settled`` →
    ``timekeeping.paid_until``) – EINE
    Regel für Tor (``_absence`` · ``_end`` · ``_void_problem``) und Ansicht (``time_view``)."""
    return tk.paid(d, book.paid)


def end_from(book: Book, a: TimeEntry) -> Optional[date]:
    """►►► **Bis wann frühestens lässt sich das Ende einer Absenz ändern?** ◄◄◄ Geprüft wird nur an
    den Tagen, die sich ändern: das neue Ende darf frühestens der letzte abgeschlossene Tag sein (die
    Tage danach fallen weg), nie vor dem Beginn. ``None`` = die Absenz ist ganz abgeschlossen (ihr Ende
    ist abgerechnet) – dann bleibt sie, wie sie ist. Gelesen von ``_end`` (Tor) und der Ansicht
    (``AbsenceOut.end_from``)."""
    if absence_closed(book, a.until or a.day):
        return None
    return a.day if book.paid is None else max(a.day, book.paid)


def _label(a: TimeEntry) -> str:
    art = tk.ART_BY_KEY.get(a.art or "")
    return art.label if art else (a.art or "Absenz")


def _end(book: Book, data, now: datetime) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    """►►► **«Ende ändern»** – eine Absenz bekommt ein neues Ende (kürzer oder länger). ◄◄◄ Ein
    gewöhnlicher Ersatz-Eintrag mit demselben Beginn (``replaces_id``); der unveränderte Teil
    bleibt, abgeschlossen (``absence_closed``) sind nur die Tage, die wegfallen oder dazukommen."""
    old = _live_row(book, data.replaces_id, ("absence",))
    if old is None:
        return None, NotFound(f"Die Absenz «{data.replaces_id}» gibt es nicht (mehr).")
    if (data.day not in (None, old.day) or data.art or data.minutes is not None or data.note
            or data.time or data.vacation_minutes is not None
            or data.event_day not in (None, old.event_day)):
        return None, Invalid("An einer Absenz lässt sich nur das Ende ändern – sonst zurücknehmen "
                                     "und neu erfassen.")
    if data.until is None:
        return None, Invalid("Das neue Ende fehlt.")
    until, was = data.until, old.until or old.day
    if until == was:
        return None, None                       # unverändert = keine Änderung
    if until < old.day:
        return None, Invalid(f"Das Ende liegt vor dem Beginn ({_clock.day(old.day)}).")
    if (until - old.day).days > 366:
        return None, Invalid("Eine Absenz dauert höchstens ein Jahr – bitte aufteilen.")
    earliest = end_from(book, old)
    if earliest is None:
        return None, Conflict(tk.paid_sentence(was, f"«{_label(old)}» bis {_clock.day(was)}"))
    if until < earliest:
        return None, Conflict(tk.paid_sentence(until + timedelta(days=1), "die Absenz an diesem Tag")
                              + f" Frühestes Ende: {_clock.day(earliest)}.")
    if until > was:
        later = was + timedelta(days=1)
        span = _span_problem(book, old.minutes, later, until) or _comp_problem(book, old.art, later, until)
        if span is not None:
            return None, span
    return TimeEntry(kind="absence", day=old.day, until=until, art=old.art, minutes=old.minutes,
                     event_day=old.event_day, note=old.note, source=old.source,
                     replaces_id=old.id), None


def _void_problem(book: Book, actor: UserProfile, old: TimeEntry, today: date) -> Optional[Rejected]:
    """Eine Rücknahme ändert jeden Tag des Eintrags – also muss jeder offen sein (Stempel:
    ``stamp_closed``; Buchung: 7 Tage; Absenz: ``absence_closed``). Eine Absenz, die abgeschlossen begann, aber offen
    endet, wird nicht zurückgenommen, sondern gekürzt: «Ende ändern» auf den letzten abgeschlossenen
    Tag."""
    if old.kind == "booking":
        return Conflict(tk.closed_sentence(old.day)) if tk.closed(old.day, today) else None
    if old.kind != "absence":
        return _locked(book, actor, old.day) if stamp_closed(book, actor, old.day, today) else None
    if not absence_closed(book, old.day):
        return None
    earliest = end_from(book, old)
    if earliest is None:
        return Conflict(tk.paid_sentence(old.day, f"«{_label(old)}»"))
    return Conflict(f"«{_label(old)}» begann am {_clock.day(old.day)} – das ist abgeschlossen. "
                    f"Zurückgenommen wird nur der offene Teil: «Ende ändern» auf den "
                    f"{_clock.day(earliest)}.")


def _payout_void_problem(book: Book, actor: UserProfile, old: TimeEntry) -> Optional[Rejected]:
    """►► **Eine Buchung zurücknehmen** – nur eine Auszahlung (sonst bucht man gegen), nur wer
    bucht, und nur, solange die Abrechnung, die sie bezahlt (der Folgemonat), in keiner
    Zahlungsdatei steht (Lohn 2b, W3). ◄◄ Die 7-Tage-Regel prüft ``_void_problem``."""
    if old.kind != "booking":
        return None
    if old.art != tk.PAYOUT:
        return Invalid("Eine Buchung nimmt man nicht zurück – eine Gegenbuchung korrigiert sie; "
                       "zurückgenommen wird nur eine Auszahlung.", field="replaces_id")
    if not policy.may(actor, "time.booking"):
        return Forbidden(policy.RULES["time.booking"].why)
    paid = _clock.next_month(old.day)
    if paid in book.filed:
        return Conflict(f"Die Auszahlung vom {_clock.day(old.day)} steht mit der Abrechnung "
                        f"{_clock.MONTHS[paid.month - 1]} {paid.year} in einer Zahlungsdatei – "
                        f"zurückgenommen wird sie nicht mehr.", code="filed")
    return None


def voidable(book: Book, actor: UserProfile, r: TimeEntry, today: date) -> bool:
    """►► **Lässt sich diese Buchung zurücknehmen?** – Auskunft für den Knopf, dieselbe Regel wie
    das Tor der Rücknahme (``_void_problem`` · ``_payout_void_problem``). ◄◄"""
    return r.kind == "booking" and r.art == tk.PAYOUT and _void_problem(book, actor, r, today) is None \
        and _payout_void_problem(book, actor, r) is None


def _other(book: Book, actor: UserProfile, data, now: datetime
           ) -> tuple[Optional[TimeEntry], Optional[Rejected]]:
    """Rücknahme, Buchung."""
    today = _clock.local_day(now)
    if data.kind == "void":
        old = _live_row(book, data.replaces_id, tk.STAMPS + ("absence", "booking"))
        if old is None:
            return None, NotFound(f"Den Eintrag «{data.replaces_id}» gibt es nicht (mehr).")
        void = _payout_void_problem(book, actor, old) or _void_problem(book, actor, old, today)
        if void is not None:
            return None, void
        if old.kind in tk.STAMPS:
            seq = sequence_problem(around(
                [r for r in book.live if r.kind in tk.STAMPS and r is not old], old.day))
            if seq:
                return None, Invalid(seq)
        return TimeEntry(kind="void", day=old.day, replaces_id=old.id), None
    if not policy.may(actor, "time.booking"):
        return None, Forbidden(policy.RULES["time.booking"].why)
    if data.day is None:
        return None, Invalid("Für eine Buchung fehlt das Datum.")
    if tk.closed(data.day, today):
        return None, Conflict(tk.closed_sentence(data.day), field="day")
    hours, vac = data.minutes or 0, data.vacation_minutes or 0
    if data.art == tk.VACATION_CUT and (hours or vac > 0):
        return None, Invalid("Eine Ferienkürzung senkt nur die Ferien (negativ) – oder 0 mit Grund "
                             "«nicht gekürzt».", field="minutes" if hours else "vacation_minutes")
    if not hours and not vac and data.art != tk.VACATION_CUT:
        return None, Invalid("Stunden oder Ferien angeben.")
    if max(abs(hours), abs(vac)) > 5000 * 60:
        return None, Invalid("So viele Stunden auf einmal sind kein Übertrag – bitte prüfen.")
    if not (data.note or "").strip():
        return None, Invalid("Grund angeben – er steht später an der Buchung.", field="note")
    if data.art not in tk.BOOKING_ARTS:
        return None, Invalid("Die Art der Buchung fehlt: " + ", ".join(
            f"«{v}» ({k})" for k, v in tk.BOOKING_ARTS.items()) + ".", field="art")
    if data.art == tk.PAYOUT:
        payout = payout_problem(book, data.day, hours, vac, now)
        if payout is not None:
            return None, payout
    return TimeEntry(kind="booking", day=data.day, art=data.art, minutes=hours,
                     vacation_minutes=vac, note=data.note.strip()), None


def payout_problem(book: Book, day: date, minutes_: int, vacation: int, now: datetime
                   ) -> Optional[Rejected]:
    """►► **Darf das Stundenkonto ausbezahlt werden?** (Lohn 2b, Soll d2b §1.5) ◄◄ Nur mit
    Lohnvertrag, nur Stunden (Ferien nie in Geld, OR 329d Abs. 2), das Konto sinkt – und **die
    ganze Folge** hält: mit dieser Buchung bleibt das Konto nach jeder Auszahlung ab ihrem Tag
    (Buchungen desselben Tages mit) bei null oder darüber."""
    if vacation:
        return Invalid("Ferien dürfen während des Arbeitsverhältnisses nicht durch Geld abgegolten "
                       "werden (OR 329d).", field="vacation_minutes")
    if minutes_ >= 0:
        return Invalid("Eine Auszahlung senkt das Stundenkonto – Stunden negativ angeben, z. B. "
                       "−10:00.", field="minutes")
    if day > _clock.local_day(now):
        return Invalid("Eine Auszahlung trägt keinen Tag in der Zukunft.", field="day")
    if wage_contract(book, day) is None:
        return Invalid(f"Am {_clock.day(day)} besteht kein Vertrag mit Lohn – ausbezahlt wird nur "
                       f"mit Lohn.", field="day")
    after = trial(book, TimeEntry(kind="booking", art=tk.PAYOUT, day=day, minutes=minutes_))
    days = sorted({r.day for r in after.live if r.kind == "booking" and r.art == tk.PAYOUT
                   and r.day >= day})
    led = ledger(after, days[-1], now)
    worst = min(days, key=lambda d: led.booked.get(d, 0))
    if led.booked.get(worst, 0) < 0:
        most = tk.hm(max(0, led.booked[worst] - minutes_))
        if worst == day:
            return Invalid(f"Das Stundenkonto am {_clock.day(day - timedelta(days=1))} beträgt nur "
                           f"{most} h.", field="minutes")
        return Invalid(f"Sonst reicht das Stundenkonto nicht mehr für die Auszahlung vom "
                       f"{_clock.day(worst)} – höchstens {most} h.", field="minutes")
    planned = planned_comp(after, _clock.local_day(now))
    if planned and led.account < planned:
        return Invalid(f"{tk.hm(planned)} h sind schon als Kompensation geplant – höchstens "
                       f"{tk.hm(max(0, led.account - planned - minutes_))} h.", field="minutes")
    return None


def entry_problem(book: Book, actor: UserProfile, data, now: datetime
                  ) -> tuple[list[TimeEntry], Optional[Rejected]]:
    """►►► **Darf dieser Eintrag geschrieben werden?** ◄◄◄ Gibt die neuen Einträge zurück (einen,
    bei einer Pause zwei) oder den Grund (eine Abweisung aus ``domain/errors``, nicht geworfen).
    ``([], None)`` = nichts zu tun (unverändert). Die zweite Form derselben Regel ist
    ``assert_entry``."""
    if not may_see(actor, book.person):
        return [], Forbidden(policy.RULES["time.see"].why)
    if data.kind == tk.PAUSE:
        return _pause(book, actor, data, now)
    if getattr(data, "until_time", None) is not None:
        return [], Invalid("Ein Ende mit Uhrzeit gibt es nur bei einer Pause.", field="until_time")
    if data.kind in tk.STAMPS:
        entry, problem = _stamp(book, actor, data, now)
    elif data.kind == "absence":
        entry, problem = (_end if data.replaces_id is not None else _absence)(book, data, now)
    else:
        entry, problem = _other(book, actor, data, now)
    return ([entry] if entry is not None else []), problem


def assert_entry(book: Book, actor: UserProfile, data, now: datetime) -> list[TimeEntry]:
    entries, problem = entry_problem(book, actor, data, now)
    if problem is not None:
        raise problem
    return entries


def _write(db: Session, actor: UserProfile, person: UserProfile, entry: TimeEntry) -> TimeEntry:
    entry.person_object_id = person.object_id
    entry.created_by = actor.id
    db.add(entry)
    db.flush()
    return entry


def record(db: Session, actor: UserProfile, person: UserProfile, data) -> list[TimeEntry]:
    """►►► **Die EINE Schreibstelle der Zeiterfassung.** ◄◄◄ Sperren, prüfen, schreiben –
    committet nicht (der Router schliesst ab). Eine Pause sind zwei Einträge derselben Anfrage."""
    locks.person(db, person.id)
    book = load(db, person)
    return [_write(db, actor, person, e) for e in assert_entry(book, actor, data, _clock.utcnow())]


def preview(db: Session, actor: UserProfile, person: UserProfile, data) -> dict:
    """►►► **Die Wirkung vor dem Speichern** – dieselbe Prüfung wie ``record``, ohne zu
    schreiben. Für eine Absenz: Arbeitstage, Stunden, was sie ersetzt und die Ferien danach
    (frei am Ende ihres Jahres: Übertrag + Anspruch − bezogen und geplant, mit dieser Absenz)."""
    now = _clock.utcnow()
    book = load(db, person)
    entries, problem = entry_problem(book, actor, data, now)
    out: dict = {"problem": problem.detail if problem else None}
    entry = entries[0] if len(entries) == 1 else None
    if entry is None or entry.kind != "absence":
        return out
    until = entry.until or entry.day
    horizon = max([until] + [a.until or a.day for a in absences(book)])
    old = ledger(book, horizon, now)
    # «Ende ändern»: die neue Fassung tritt an die Stelle der alten – ohne sie und mit ihrem
    # Alter (``root``), wie nach dem Speichern. Gerechnet auf einer Kopie (``trial``).
    gone = _live_row(book, entry.replaces_id, ("absence",))
    then = trial(book, entry, gone)
    new = ledger(then, horizon, now)
    due = proof_due(then, entry)                 # solange sie gilt – an ihren eigenen Tagen
    # Ferien danach = frei am Ende des Jahres der Absenz (Übertrag + Anspruch − bezogen und
    # geplant, mit dieser Absenz) – unbezahlter Urlaub kürzt den Anspruch.
    after = vacation_until(then, new, date(until.year, 12, 31))
    days = workdays_in(book, entry.day, until)
    labels: dict[str, int] = defaultdict(int)
    for d in days:
        was = old.days[d].absence
        if was is not None and was is not gone and was.art in tk.ART_BY_KEY:
            labels[tk.ART_BY_KEY[was.art].label] += 1
    art = tk.ART_BY_KEY[entry.art]
    out.update(
        workdays=len(days), minutes=sum(absence_minutes(book, entry, d) for d in days),
        replaces=", ".join(f"{k} an {n} Tag{'en' if n > 1 else ''}" for k, n in labels.items())
        or None,
        vacation_after=after,
        account_after=new.account - planned_comp(then, _clock.local_day(now)) if art.effect == "comp" else None,
        proof=art.proof if due is not None else None,
        proof_from=tk.proof_from(art) if due is not None else None)
    return out


def swipe(db: Session, actor: UserProfile, person: UserProfile, direction: str,
          key: str) -> Optional[str]:
    """Ein Wisch – Serverzeit. Derselbe Schlüssel zweimal schreibt nichts (es ist derselbe
    Wisch); eine Richtung, die schon gilt (zweites Gerät, veraltete Seite), schreibt auch nichts
    – dann kommt der Satz zurück, der es sagt. ``None`` = geschrieben (oder derselbe Wisch noch
    einmal)."""
    # Zuerst das Recht: auch «derselbe Wisch noch einmal» verrät nichts über eine fremde Person.
    policy.require(actor, "time.see", person.object_id)
    locks.person(db, person.id)
    # Der Schlüssel gilt je Person: derselbe Schlüssel einer anderen Person ist ein anderer Wisch.
    if db.query(TimeEntry.id).filter(TimeEntry.person_object_id == person.object_id,
                                     TimeEntry.idem_key == key).first() is not None:
        return None
    book = load(db, person)
    now = _clock.utcnow()
    run = running(book, now)
    if run is not None and direction == "in":
        return f"Schon da – «Kommen» um {clock(run.at)} läuft. Jetzt ist «Gehen» dran."
    if run is None and direction == "out":
        return "Schon gegangen – jetzt ist «Kommen» dran."
    problem = stamp_problem(book, actor, direction, now, now)
    if problem is not None:
        raise problem
    _write(db, actor, person, TimeEntry(
        kind=direction, day=_clock.local_day(now), at=now, source="swipe", idem_key=key))
    return None
