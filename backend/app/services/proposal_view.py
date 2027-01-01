"""►►► **Was ein Vorschlag zeigt – alles, in Worten.** ◄◄◄

Der Mensch entscheidet nur über das, was er sieht: jeder Wert steht da (``values``), Datensätze mit
Nummer und Name, eine Änderung mit dem, was jetzt dort steht. Was fehlt, steht dabei (``missing``),
und wo entschieden wird, sagt ``handgriff.opens``. Gelesen wird als die Person, die hinsieht."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..domain import assets, checks, logins
from ..domain import template as tpl
from ..models import Order, UserProfile
from ..schemas.assistant import HandgriffOut, MailOut, Value
from . import handgriff as hg
from . import record_labels

#: Wörter, wo der erste Satzteil der Beschreibung keines ist («Objektnummer (9-stellig) der …»).
WORDS = {"also": "Dazu auch", "currency": "Währung", "asset_class": "Klasse",
    "about": "Betrifft", "account": "Konto", "amount": "Betrag", "article": "Artikel", "at": "Zeitpunkt",
    "bcc": "Bcc", "belongs_to": "Gehört zu", "inquiry": "Aus der Anfrage", "body": "Text", "business": "Für die Firma",
    "cc": "Cc", "channel": "Kanal", "city": "Ort", "company": "Gesellschaft", "company_name": "Firma",
    "company_object_id": "Firma", "count": "Anzahl", "country": "Land", "day": "Tag", "deadline": "Frist aus",
    "device": "Gerät", "document": "Dokument", "documents": "Dokumente", "due": "Fertig bis", "holder": "Ort", "since": "Seit", "owner": "Gehört",
    "is_own": "Eigene Gesellschaft", "kind": "Art", "language": "Sprache", "legal_form": "Rechtsform",
    "designation": "Bezeichnung", "line": "Ware-Zeile", "lines": "Positionen", "lot": "Los", "name": "Name", "not_before": "Nicht vor",
    "object_id": "Datensatz", "order": "Auftrag", "party": "Person", "person": "Person", "piece": "Stück",
    "price": "Preis", "quantity": "Menge", "reason": "Grund", "reference": "Ihre Referenz", "refs": "Hängt an", "removals": "Ausbau",
    "role": "Rolle", "street1": "Strasse", "street2": "Zusatz", "subject": "Betreff", "sure": "Rückfrage bestätigt", "tax_code": "MWST",
    "template": "Vorlage", "text": "Bezeichnung", "to": "An", "uid_number": "UID", "unit": "Einheit",
    "until": "Bis und mit", "valid_until": "Gültig bis", "lead_days": "Erinnern, Tage vorher",
    "version": "Fassung", "viewers": "Nur sichtbar für", "zip": "PLZ",
    "email": "E-Mail", "facts": "Angaben", "replaces": "Löst ab", "translates": "Übersetzt", "signers": "Unterschreiben",
    "machine": "Maschine", "key": "Schlüssel", "monthly_wage": "Monatslohn brutto",
    "flat_expenses": "Pauschalspesen je Monat", "flat_expenses_kind": "Art der Pauschale",
    "ahv_allowance_waived": "Verzicht auf AHV-Freibetrag", "overtime_included": "Überstunden abgegolten", "rates": "Sätze", "people": "Personen",
    "content": "Inhalt", "min_stock": "Mindestbestand", "deadline_template": "Vorlage für die Frist",
    "deadline_lead_days": "Vorlauf der Frist in Tagen", "part": "Teil", "certificate": "Zeugnis",
    "answers": "Antworten", "rate": "Satz", "checksum": "Prüfsumme", "events": "Zahlungen",
    "staff": "Vollzeitstellen", "audit": "Verzicht auf Revisionsstelle", "review": "Bericht der Revisionsstelle",
    "rules": "Regeln", "pay_reference": "Zahlungsreferenz", "number": "Nummer", "pays": "Bezahlt",
    "customs_value": "Zollwert", "due_days": "Zahlungsfrist in Tagen", "ownership": "Eigentum",
    "incoterm_place": "Ort der Lieferbedingung", "deposit_percent": "Anzahlung in Prozent",
    "deposit_amount": "Anzahlung brutto", "title": "Titel", "file": "Datei", "files": "Datei", "art": "Art",
    "step": "Schritt", "what": "Was", "who": "Wer kann das", "where": "Wo", "checks": "Prüfpunkte", "uses": "Womit", "after": "Nach Schritt",
    "ask": "Frage", "form": "Antwort", "expect": "Soll", "nominal": "Soll", "by": "Wer prüft", "if_bad": "Wenn nicht gut", "rework_max": "Nacharbeiten höchstens",
    "photo_ok": "Mit Foto", "sometimes": "Nur manchmal",
    "first_name": "Vorname", "last_name": "Nachname", "new_company": "Neue Firma", "new_address": "Neue Adresse", "street": "Strasse",
}

#: Eine Auswahl (Position, Anschrift, Konto bei einem Anbieter) – ihr Wort statt des Schlüssels.
CHOICES = {("kind", "goods"): "Ware", ("kind", "service"): "Arbeit", ("kind", "work"): "Arbeit",
           ("account", "private"): "Privat", ("account", "business"): "Geschäft",
           **{("via", k): w for k, w in logins.VIA.items()}, **{("second", k): w for k, w in logins.SECOND.items()},
           **{("where", k): w for k, w in tpl.WORDS["where"].items()}, **{("form", k): w for k, w in checks.FORMS.items()},
           **{("by", k): w for k, w in checks.BY.items()}, **{("if_bad", k): w for k, w in checks.IF_BAD.items()},
           **{("asset_class", k): c.word for k, c in assets.CLASSES.items()}}


def word(op: Optional[hg.Operation], key: str) -> str:
    """Wie ein Feld heisst – das feste Wort, sonst der Anfang seiner Beschreibung, sonst es selbst."""
    if key in WORDS:
        return WORDS[key]
    props = (op.schema.get("properties") or {}) if op else {}
    said = str((props.get(key) or {}).get("description") or "")
    first = re.split(r"[.,;:(–=]| \|", said, maxsplit=1)[0].strip(" «»'")
    return first if 2 < len(first) <= 32 and not first.startswith("Objektnummer") else key.replace("_", " ")


def _choice(key: str, value: Any) -> str:
    return CHOICES.get((key, value), "") if isinstance(value, str) else ""


def shown(value: Any, names: dict[int, Any]) -> str:
    """Ein Wert, wie ein Mensch ihn liest – nie gekürzt."""
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "Ja" if value else "Nein"
    if isinstance(value, int) and value in names:
        return f"{value} {names[value].name}".strip()
    if isinstance(value, dict):
        if set(value) == {"object_id"}:
            return shown(value["object_id"], names)
        said, rest = [], dict(value)
        if {"what", "who"} <= set(rest):
            return _step_said(rest, names)
        if {"ask", "form"} <= set(rest):
            return _check_said(rest, names)
        if {"text", "quantity", "unit", "price"} <= set(rest):     # eine Position liest sich wie auf der Rechnung
            said = [f"{rest.pop('quantity')} {rest.pop('unit')} {rest.pop('text')}, {rest.pop('price')}"]
        return ", ".join(said + [f"{word(None, k)}: {_choice(k, v) or s}"
                                 for k, v in rest.items() if (s := shown(v, names))])
    if isinstance(value, list):
        said = [s for v in value if (s := shown(v, names))]
        return ("\n" if any("\n" in s for s in said) else " | ").join(said)
    return str(value)


def _step_said(step: dict[str, Any], names: dict[int, Any]) -> str:
    """Ein Schritt, am Auftrag wie in der Vorlage: «Was» zuerst, und je Prüfpunkt eine Zeile."""
    order = ["what", "who", "where", "sometimes", "text", "uses", "documents"]
    said = [f"{'Anleitung' if k == 'text' else word(None, k)}: {_choice(k, v) or s}"
            for k in [*order, *(k for k in step if k not in (*order, "checks"))] if (s := shown(v := step.get(k), names))]
    points = [f"Prüfpunkt {j}: {shown(c, names)}" for j, c in enumerate(step.get("checks") or [], start=1)]
    return "\n".join([", ".join(said), *points])


def _check_said(check: dict[str, Any], names: dict[int, Any]) -> str:
    """Ein Prüfpunkt: die Frage, das Soll mit Toleranz in Worten («5 mm −0.1 +0.5»), dann der Rest."""
    soll = checks.soll_text(check)
    rest = {k: v for k, v in check.items() if k != "ask" and not (soll and k in ("expect", "nominal", "minus", "plus", "unit"))}
    return ", ".join([str(check["ask"]), *([f"Soll {soll}"] if soll else []),
                      *(f"{word(None, k)}: {_choice(k, v) or s}" for k, v in rest.items() if (s := shown(v, names)))])


def _targets(h: hg.Handgriff, op: Optional[hg.Operation], now: Optional[dict[str, Any]],
             names: dict[int, Any]) -> list[Value]:
    """►► **Was die Handlung trifft, soweit es im Pfad steht** ◄◄ – ein anderer Datensatz als der der Karte, der
    Schritt, der Monat, und bei einer Zeile (Anschrift, Position), welche es ist."""
    path = str(h.payload.get("path") or "")
    if op is None:
        return []
    out = []
    if op.method in ("POST", "DELETE") and hg.opens(op, None) == "take":
        # Was wirklich geschieht, sagt die Handlung selbst – die Zeile darüber schrieb die KI.
        out.append(Value(field="path.what", word="Was geschieht", after=re.sub(r"\s*\([A-Z]\d+[^)]*\)", "", op.summary)))
    for name, said in hg.path_values(op, path):
        number = int(said) if said.isdigit() else 0
        if name == "object_id" and number and number != h.object_id:
            out.append(Value(field="path.object", word="Datensatz", after=shown(number, names)))
        elif name in hg.PATH_WORDS:
            out.append(Value(field=f"path.{name}", word=hg.PATH_WORDS[name],
                             after=shown(number, names) if number in names else said))
    if now is not None and re.search(r"/(lines|addresses)/\d+$", path):
        row = now.get("text") or ", ".join(str(now[k]) for k in ("street1", "zip", "city") if now.get(k))
        out.append(Value(field="path.row", word="Zeile", after=str(row)))
    return out


def _same(before: str, after: str) -> bool:
    """Derselbe Wert – auch «100» und «100.00»."""
    if before == after:
        return True
    try:
        return Decimal(before) == Decimal(after)
    except InvalidOperation:
        return False


def _empty(key: str, value: Any) -> str:
    """Ein Wert, der ausdrücklich leer ist, ist auch einer – beim Schloss der wichtigste."""
    if key == "viewers":
        return "nur ich" if value == [] else "alle (offen, ohne Schloss)"
    return "keine" if value == [] else "leer"


def _values(h: hg.Handgriff, op: Optional[hg.Operation], body: Any, now: Optional[dict[str, Any]],
            names: dict[int, Any]) -> list[Value]:
    """Jeder Wert – eine Änderung mit dem, was jetzt dort steht; was schon so ist, fällt weg."""
    if not isinstance(body, dict):
        return []
    changes = h.payload.get("method") in ("PATCH", "PUT")
    out = _targets(h, op, now, names)
    for key, raw in body.items():
        value = hg.unpacked(raw)
        after = _choice(key, value) or shown(value, names)
        if key == "sure" and h.payload.get("ask"):      # die Frage, die mit Ja beantwortet ist (``handgriff._question``)
            after = f"{h.payload['ask']} {after}"
        known = now is not None and key in now
        before = (_choice(key, now[key]) or shown(now[key], names)) if known else ""
        if known and _same(before, after):
            continue
        if not after and not changes:
            # Beim Anlegen ist ein leeres Feld nichts; sonst sagt es, was geschieht.
            if key != "viewers" and hg.opens(op, body) != "take":
                continue
            after = _empty(key, value)
        out.append(Value(field=key, word=word(op, key), before=before, after=after, known=known))
    return out


def _mail(h: hg.Handgriff, body: Any, names: dict[int, Any]) -> Optional[MailOut]:
    if h.payload.get("path") != "/api/v1/erp/messages" or not isinstance(body, dict):
        return None

    def who(key: str) -> list[str]:
        found = body.get(key)
        return [shown(n, names) for n in found] if isinstance(found, list) else []
    return MailOut(to=who("to"), cc=who("cc"), bcc=who("bcc"), documents=who("documents"),
                   subject=str(body.get("subject") or ""), body=str(body.get("body") or ""),
                   incoming=body.get("incoming") is True)


def _state(h: hg.Handgriff) -> str:
    return "done" if h.done is not None else "dropped" if h.dropped else "open"


def _missing(h: hg.Handgriff, op: Optional[hg.Operation]) -> str:
    """Was noch fehlt – in den Worten der Maske («E-Mail»), nicht in denen der Schnittstelle («email: fehlt»)."""
    fields = h.payload.get("missing_fields") or {}
    # Der Server nennt den genauen Pfad und dazu das Feld oben – einmal genügt.
    exact = {k: v for k, v in fields.items() if not any(o.startswith(f"{k}.") for o in fields)}
    if exact and all(str(v).strip(" .") == "fehlt" for v in exact.values()):
        return ", ".join(dict.fromkeys(word(op, k.rpartition(".")[2]) for k in exact))
    return str(h.payload.get("missing") or "")


def _step_name(db: Session, h: hg.Handgriff, said: str) -> str:
    """►► **Welcher Schritt des Auftrags gemeint ist** ◄◄ – in Worten (``steps.label``)."""
    from . import steps
    found = re.match(r"/api/v1/erp/orders/(\d+)/(steps|deviations)\b", str(h.payload.get("path") or ""))
    order = found and said.isdigit() and db.query(Order).filter(Order.object_id == int(found[1])).first()
    if not order:
        return said
    return steps.label(steps.load(db, order).steps, int(said)) or said


def _file_name(db: Session, h: hg.Handgriff) -> Optional[Value]:
    """Die Datei mit ihrem Namen statt ihres Schlüssels."""
    body = h.payload.get("body")
    key = body.get("file") if isinstance(body, dict) else None
    if not isinstance(key, str) or not key:
        return None
    from ..models import Attachment
    found = db.query(Attachment.filename).filter(Attachment.token == key).first()
    return Value(field="file", word="Datei", known=False,
                 after=(found[0] or "ohne Namen") if found else "nicht mehr da")


def _with_units(db: Session, body: Any) -> Any:
    """Das Material eines Schritts mit seiner Einheit («1.5 m», ``uses.kinds``) – nur für die Anzeige."""
    step = hg.unpacked(body["step"]) if isinstance(body, dict) and "step" in body else None
    used = step.get("uses") if isinstance(step, dict) else None
    if not isinstance(used, list) or not all(isinstance(u, dict) for u in used):
        return body
    from . import uses
    kinds = uses.kinds(db, {u["article"] for u in used if isinstance(u.get("article"), int)})

    def much(u: dict[str, Any]) -> dict[str, Any]:
        kind = kinds.get(u["article"]) if isinstance(u.get("article"), int) else None
        return {**u, "quantity": f"{u['quantity']} {kind.unit}".strip()} if kind and u.get("quantity") else u
    return {**body, "step": {**step, "uses": [much(u) for u in used]}}


def view(db: Session, found: list[hg.Handgriff], viewer: Optional[UserProfile] = None, *,
         fresh: bool = True) -> list[HandgriffOut]:
    """►► **Die Karten** – Name des Datensatzes, Quelle, Zustand, jeder Wert; ``viewer`` = wer
    hinsieht (ohne: nur Offenes). ``fresh=False`` lässt weg, wie es jetzt ist (je Änderung ein Abruf) – für Listen,
    die keine Karte zeigen. ◄◄"""
    from .ai_tools import reader
    viewer = viewer or reader()
    bodies = {h.id: h.payload.get("body") for h in found}
    now = {h.id: hg.current(h, viewer, db) for h in found if fresh and h.is_open}
    wanted = {h.object_id for h in found} | hg._numbers(list(bodies.values()))
    wanted |= {int(n) for h in found for n in re.findall(r"(?<!\d)\d{9}(?!\d)", str(h.payload.get("path") or ""))}
    for h in found:
        if now.get(h.id) and isinstance(bodies[h.id], dict):
            wanted |= hg._numbers([now[h.id].get(k) for k in bodies[h.id]])
        if isinstance(bodies[h.id], dict):
            wanted |= hg._numbers([hg.unpacked(v) for v in bodies[h.id].values()])
    names = record_labels.labels(db, wanted)
    out = []
    for h in found:
        op = hg.operation_for(h.payload.get("method") or "", h.payload.get("path") or "")
        rec, body = names.get(h.object_id), bodies[h.id]
        out.append(HandgriffOut(
            id=h.id, at=h.at, object_id=h.object_id, label=rec.name if rec else "",
            line=str(h.payload.get("line") or ""), method=h.payload.get("method") or "",
            path=h.payload.get("path") or "", body=body, state=_state(h), rev=h.rev,
            result=(h.done or {}).get("result"), talk=h.talk,
            source="Mail" if h.message is not None else "Claude" if h.payload.get("mcp") is not None else "Gespräch",
            summary=op.summary if op else "", opens=hg.opens(op, body),
            missing=_missing(h, op) if h.is_open else "",
            missing_fields=h.payload.get("missing_fields") or {} if h.is_open else {},
            values=[file if v.field == "file" and (file := _file_name(db, h))
                    else v.model_copy(update={"after": _step_name(db, h, v.after)}) if v.field in ("path.n", "after", "step") else v
                    for v in _values(h, op, _with_units(db, body), now.get(h.id), names)], mail=_mail(h, body, names)))
    return out
