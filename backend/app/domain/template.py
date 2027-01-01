"""►►► **Der Inhalt einer Vorlage – EINE Form** (Zielbild Fassung 9, Teil 5; Bauplan E2). ◄◄◄

Eine Vorlage hat Fassungen (``versions``, append-only); der Inhalt einer Fassung ist ein JSON-Objekt
mit genau diesen Teilen. Was E2 kann, steht hier – jede spätere Etappe fügt eine Wahl hinzu, nie
eine zweite Form:

- ``start.pieces`` – womit der Auftrag beginnt (E10a): ``none`` (ohne Stück) · ``new`` (neue Stücke eines Artikels
  entstehen beim Anlegen) · ``existing`` (vorhandene Stücke – aus dem Lager oder vom Kunden – werden gegriffen) ·
  ``from`` (aus einem Stück, E14: beim Anlegen nennt man das Gerät und was daraus kommt – ``services/removals``).
- ``billing`` – **die Verrechnung, EINE Frage** (R45, E4; E5 Runde 2, D1): ``none`` (keine Rechnung) ·
  ``at_end`` (Rechnung am Schluss) · ``offer`` (Offerte → Schlussrechnung: die Arbeit beginnt mit der
  Zusage) · ``deposit`` (Offerte → Anzahlung x % → Schlussrechnung) mit ``deposit_percent`` (ganze Zahl
  1–100, Pflicht genau bei ``deposit``). **Pflichtwahl ohne Vorbelegung**: fehlt sie, ist das eine Lücke
  (T1). Früher zwei Schalter («Geld vorher» und «Rechnung am Schluss»); Migration 224 hat jede Fassung
  abgebildet – ein widersprüchliches Paar gibt es nicht mehr. ``money_before`` und ``invoices_at_end``
  sind nur noch Lesarten dieser einen Wahl.
- ``steps`` – **die Schritte der Reihe nach** (E10a, R28): je Schritt ``what`` (Titel, Pflicht), ``text`` (die
  Anleitung), ``who`` (eine oder mehrere Fähigkeiten, Pflicht – «Wer kann das?»), ``where`` (``here`` bei uns ·
  ``customer`` beim Kunden · ``away`` auswärts), ``sometimes`` (``false`` immer · ``true`` manchmal, Pflichtwahl) und
  ``documents`` (Unterlagen: Objektnummern von Dokumenten), ``checks`` (die Prüfpunkte, E11 – ``domain/checks``) und
  ``uses`` («Womit», E12 – ``domain/uses``: Material mit Menge je Stück, ein Betriebsmittel ohne Menge).
- ``finish`` – **der Schluss** (E13, R41–R48): ``good`` wohin die guten Stücke gehen (``stock`` ins Lager ·
  ``customer`` zum Kunden; Pflichtwahl ohne Vorbelegung, nur wenn der Start Stücke hat) und ``papers`` (freiwillig:
  ``protocol`` Prüfprotokoll · ``conformity`` Konformitätserklärung). Der Lieferschein gehört zu «zum Kunden». Eine
  Fassung ohne ``finish`` (vor E13) schliesst ab wie ``fallback_good``.

Rein: keine Datenbank. ``gaps`` nennt die Lücken als Sätze, ``clean`` prüft die Form.
"""

from __future__ import annotations

from typing import Any, Optional

from . import checks as dc
from . import uses as du
from . import competences
from .errors import Invalid
from .words import either

PIECES = ("none", "new", "existing", "from")
#: Wo ein Schritt geschieht (E10a) – bei uns · beim Kunden · auswärts.
WHERE = ("here", "customer", "away")
#: Höchstens so viele Schritte, Zeichen im Titel und in der Anleitung, Unterlagen je Schritt.
STEPS_MAX, WHAT_MAX, TEXT_MAX, DOCS_MAX = 50, 120, 4000, 20
#: ►► **Die Verrechnung – die eine Frage** (D1), in der Reihenfolge der Oberfläche. ◄◄
NONE, AT_END, OFFER, DEPOSIT = "none", "at_end", "offer", "deposit"
BILLING = (NONE, AT_END, OFFER, DEPOSIT)
#: Was die Wahl für «Geld vor der Arbeit» heisst (T2) – eine Lesart, keine zweite Angabe.
MONEY_BEFORE = {NONE: "nothing", AT_END: "nothing", OFFER: "offer", DEPOSIT: "deposit"}

#: Der Schluss (E13): wohin die guten Stücke gehen · welche Papiere die Vorlage verlangt.
GOOD = ("stock", "customer")
PAPERS = ("protocol", "conformity")

#: Die Wörter der Wahlen – generiert für die Oberfläche (``dump_vocab``).
WORDS: dict[str, dict[str, str]] = {
    "pieces": {"none": "Ohne Stück", "new": "Neue Stücke", "existing": "Vorhandene Stücke",
               "from": "Aus einem Stück"},
    "where": {"here": "Bei uns", "customer": "Beim Kunden", "away": "Auswärts"},
    "sometimes": {"false": "Immer", "true": "Manchmal"},
    "billing": {NONE: "Keine Rechnung", AT_END: "Rechnung am Schluss",
                OFFER: "Offerte → Schlussrechnung", DEPOSIT: "Offerte → Anzahlung → Schlussrechnung"},
    "good": {"stock": "Ins Lager", "customer": "Zum Kunden"},
    "papers": {"protocol": "Prüfprotokoll", "conformity": "Konformitätserklärung"},
}


def empty() -> dict[str, Any]:
    """Der Inhalt einer neuen Vorlage – mit der offenen Pflichtwahl «Verrechnung»."""
    return {"start": {"pieces": "none"}, "billing": None, "steps": [], "finish": {"good": None, "papers": []}}


def _pick(value: Any, allowed: tuple[str, ...], field: str, nullable: bool = False) -> Any:
    if value is None and nullable:
        return None
    if value not in allowed:
        raise Invalid(f"«{value}» geht hier nicht. Möglich: {', '.join(allowed)}.", field=field)
    return value


def clean(raw: Any) -> dict[str, Any]:
    """Der Inhalt aus einer Eingabe – genau die bekannten Teile, sonst abgewiesen (nie still)."""
    if not isinstance(raw, dict):
        raise Invalid("Der Inhalt einer Vorlage ist ein Objekt.", field="content")
    unknown = set(raw) - {"start", "billing", "deposit_percent", "steps", "finish"}
    if unknown:
        raise Invalid(f"Unbekannter Teil: {', '.join(sorted(unknown))}.", field="content")
    start = raw.get("start") or {}
    choice = _pick(raw.get("billing"), BILLING, "content.billing", nullable=True)
    out = {
        "start": {"pieces": _pick(start.get("pieces", "none"), PIECES, "content.start.pieces")},
        "billing": choice,
        "steps": clean_steps(raw.get("steps")),
    }
    out["finish"] = clean_finish(raw.get("finish"))
    percent = _percent(raw.get("deposit_percent"))
    if choice == DEPOSIT:
        out["deposit_percent"] = percent
    elif percent is not None:
        raise Invalid(f"Einen Anteil der Anzahlung gibt es nur bei «{WORDS['billing'][DEPOSIT]}».",
                      field="content.deposit_percent")
    return out


def clean_finish(raw: Any) -> dict[str, Any]:
    """►► **Der Schluss aus einer Eingabe** (E13) – ``good`` und ``papers``, sonst abgewiesen. ◄◄"""
    if raw is None:
        return {"good": None, "papers": []}
    if not isinstance(raw, dict):
        raise Invalid("Der Schluss ist ein Objekt.", field="content.finish")
    unknown = set(raw) - {"good", "papers"}
    if unknown:
        raise Invalid(f"Schluss: unbekannter Teil {', '.join(sorted(unknown))}.", field="content.finish")
    papers = raw.get("papers") or []
    if not isinstance(papers, list) or any(p not in PAPERS for p in papers):
        raise Invalid(f"Schluss: Papiere sind eine Liste aus {', '.join(PAPERS)}.", field="content.finish.papers")
    return {"good": _pick(raw.get("good"), GOOD, "content.finish.good", nullable=True),
            "papers": [p for p in PAPERS if p in papers]}


def _text(value: Any, limit: int, field: str, what: str) -> str:
    text = str(value or "").strip()
    if len(text) > limit:
        raise Invalid(f"«{what}» hat höchstens {limit} Zeichen.", field=field)
    return text


def clean_step(raw: Any, i: int) -> dict[str, Any]:
    """►► **Ein Schritt aus einer Eingabe** – genau die bekannten Teile, nie still gekürzt. Was fehlt (Titel, Wer,
    immer/manchmal), ist eine Lücke (``gaps``), keine Abweisung: der Entwurf darf unfertig sein. ◄◄"""
    at = f"content.steps.{i}"
    if not isinstance(raw, dict):
        raise Invalid(f"Schritt {i + 1} ist ein Objekt.", field=at)
    unknown = set(raw) - {"what", "text", "who", "where", "sometimes", "documents", "checks", "uses"}
    if unknown:
        raise Invalid(f"Schritt {i + 1}: unbekannter Teil {', '.join(sorted(unknown))}.", field=at)
    who = raw.get("who") or []
    if not isinstance(who, list):
        raise Invalid(f"Schritt {i + 1}: «Wer» ist eine Liste von Fähigkeiten.", field=f"{at}.who")
    try:
        skills = competences.clean_list(who)
    except Invalid as exc:
        raise Invalid(f"Schritt {i + 1}: {exc.detail}", field=f"{at}.who") from exc
    sometimes = raw.get("sometimes")
    if sometimes is not None and not isinstance(sometimes, bool):
        raise Invalid(f"Schritt {i + 1}: «immer oder manchmal» ist ja oder nein.", field=f"{at}.sometimes")
    docs = raw.get("documents") or []
    if (not isinstance(docs, list) or len(docs) > DOCS_MAX
            or any(isinstance(d, bool) or not isinstance(d, int) for d in docs)):
        raise Invalid(f"Schritt {i + 1}: Unterlagen sind höchstens {DOCS_MAX} Nummern von Dokumenten.",
                      field=f"{at}.documents")
    return {"what": _text(raw.get("what"), WHAT_MAX, f"{at}.what", "Was"),
            "text": _text(raw.get("text"), TEXT_MAX, f"{at}.text", "Anleitung"),
            "who": skills, "where": _pick(raw.get("where", "here"), WHERE, f"{at}.where"),
            "sometimes": sometimes, "documents": list(dict.fromkeys(docs)),
            "checks": dc.clean_checks(raw.get("checks"), f"{at}.checks", f"Schritt {i + 1}"),
            "uses": du.clean_uses(raw.get("uses"), f"{at}.uses", f"Schritt {i + 1}")}


def clean_steps(raw: Any) -> list[dict[str, Any]]:
    """Die Schritte der Reihe nach (R28) – eine Liste, höchstens ``STEPS_MAX``."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise Invalid("Die Schritte sind eine Liste.", field="content.steps")
    if len(raw) > STEPS_MAX:
        raise Invalid(f"Höchstens {STEPS_MAX} Schritte.", field="content.steps")
    return [clean_step(r, i) for i, r in enumerate(raw)]


def added_step(raw: dict[str, Any]) -> dict[str, Any]:
    """►► **Ein Schritt, der nur in einem Auftrag gilt** (R86) – dieselbe Prüfung wie an der Vorlage, ohne Lücke. ◄◄ «Immer oder
    manchmal» fragt er nicht: gebraucht wird er, weil er dazukam, und mit Grund ist er doch nicht nötig."""
    if raw.get("sometimes") not in (None, True):
        raise Invalid("«Immer oder manchmal» gibt es hier nicht: der Schritt gilt nur in diesem Auftrag.", field="content.steps.0.sometimes")
    step = clean_step({**raw, "sometimes": True}, 0)
    missing = next(((f, s) for f, s in gap_fields({"steps": [step]}) if f.startswith("content.steps.")), None)
    if missing:
        raise Invalid(missing[1], field=missing[0])
    return step


def steps(content: dict[str, Any]) -> list[dict[str, Any]]:
    """Die Schritte einer Fassung (eine alte aus E2 hat keine)."""
    return [s for s in content.get("steps") or [] if isinstance(s, dict)]


def start_pieces(content: dict[str, Any]) -> str:
    """Womit der Auftrag beginnt – ``none`` · ``new`` · ``existing``."""
    value = (content.get("start") or {}).get("pieces")
    return value if value in PIECES else "none"


def _percent(value: Any) -> Optional[int]:
    """Der Anteil der Anzahlung – eine ganze Zahl 1–100 oder nichts (nie gerundet)."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise Invalid(f"«{value}» ist kein Anteil – eine ganze Zahl von 1 bis 100 (Prozent).",
                      field="content.deposit_percent")
    return value


def gap_fields(content: dict[str, Any]) -> list[tuple[str, str]]:
    """►► **Die Lücken einer Fassung** – je Feld (Pfad) ein Satz, in der Reihe der Seite; leer = freigebbar (T1). ◄◄"""
    out: list[tuple[str, str]] = []
    if billing(content) is None:
        out.append(("content.billing", "Die Verrechnung fehlt: " + either(WORDS["billing"].values()) + "."))
    if billing(content) == DEPOSIT and deposit_percent(content) is None:
        out.append(("content.deposit_percent",
                    f"Bei «{WORDS['billing'][DEPOSIT]}» fehlt der Anteil der Anzahlung (1–100 %)."))
    for i, step in enumerate(steps(content)):
        at, n = f"content.steps.{i}", i + 1
        if not step.get("what"):
            out.append((f"{at}.what", f"Schritt {n}: «Was» fehlt."))
        if not step.get("who"):
            out.append((f"{at}.who", f"Schritt {n}: «Wer kann das?» fehlt – mindestens eine Fähigkeit."))
        if step.get("sometimes") is None:
            out.append((f"{at}.sometimes", f"Schritt {n}: immer oder manchmal?"))
        for j, check in enumerate(dc.of_step(step)):
            out.extend(dc.gap_fields(check, f"{at}.checks.{j}", f"Schritt {n}, Prüfpunkt {j + 1}"))
    if start_pieces(content) != "none" and finish_good(content) is None:
        out.append(("content.finish.good", "Der Schluss fehlt: wohin gehen die guten Stücke – "
                    + either(WORDS["good"].values()) + "?"))
    return out


def gaps(content: dict[str, Any]) -> list[str]:
    """Die Lücken als Sätze (``gap_fields`` ohne Feld)."""
    return [sentence for _, sentence in gap_fields(content)]


def billing(content: dict[str, Any]) -> Optional[str]:
    """►► **Die Verrechnung der Fassung** (D1) – ``None``: noch nicht gewählt (eine Lücke). ◄◄"""
    value = content.get("billing")
    return value if value in BILLING else None


def money_before(content: dict[str, Any]) -> str:
    """Geld vor der Arbeit (R45, T2) – gelesen aus der Verrechnung: ``nothing`` · ``offer`` ·
    ``deposit``."""
    return MONEY_BEFORE.get(billing(content) or NONE, "nothing")


def deposit_percent(content: dict[str, Any]) -> Optional[int]:
    """Der Anteil der Anzahlung in Prozent – nur bei ``deposit`` (die Regel des Betriebs)."""
    value = content.get("deposit_percent")
    return value if billing(content) == DEPOSIT and isinstance(value, int) else None


def finish_good(content: dict[str, Any]) -> Optional[str]:
    """Wohin die guten Stücke am Schluss gehen (E13) – ``None``: noch nicht gewählt."""
    value = (content.get("finish") or {}).get("good")
    return value if value in GOOD else None


def fallback_good(content: dict[str, Any], from_customer: bool) -> str:
    """►► **Wohin ein gutes Stück geht** – die Wahl der Vorlage; eine Fassung ohne Schluss (vor E13): ein Stück des
    Kunden zu ihm zurück, sonst ins Lager. ◄◄"""
    return finish_good(content) or ("customer" if from_customer else "stock")


def finish_papers(content: dict[str, Any]) -> list[str]:
    """Welche Papiere der Schluss der Vorlage verlangt (ohne den Lieferschein)."""
    return [p for p in (content.get("finish") or {}).get("papers") or [] if p in PAPERS]


def invoices_at_end(content: dict[str, Any]) -> bool:
    """Stellt der Auftrag Rechnungen (Schluss, Anzahlung, Teil – R44, T7)? Jede Wahl ausser «keine
    Rechnung»."""
    return billing(content) in (AT_END, OFFER, DEPOSIT)


#: Die Teile eines Schritts – für die Fassung und für einen Schritt nur in einem Auftrag (``STEP``).
_STEP_HEAD = (
    f"what = Titel bis {WHAT_MAX} Zeichen, text = Anleitung bis {TEXT_MAX} Zeichen, who = Liste von Fähigkeiten "
    f"({', '.join(competences.COMPETENCES)}), where ({', '.join(f'{k} = {w}' for k, w in WORDS['where'].items())}), ")
_STEP_TAIL = (
    "documents = Liste von "
    f"Objektnummern von Dokumenten (Unterlagen, höchstens {DOCS_MAX}: PDF, Bild, 3D-Modell oder Video als MP4, nie "
    "vertraulich; freigegeben bleiben sie eingefroren), checks = die Prüfpunkte (höchstens "
    f"{dc.CHECKS_MAX}), je ask = Frage bis {dc.ASK_MAX} Zeichen, form "
    f"({', '.join(f'{k} = {w}' for k, w in dc.FORMS.items())}), das Soll freiwillig (ohne Soll nur festhalten): "
    "bei yesno expect (true = Ja ist gut, false = Nein ist gut), bei number nominal mit minus und plus (Toleranz "
    "≥ 0, als Text «12.5») und unit (Pflicht bei number), by (doer = wer es macht, other = jemand anderes – "
    "Pflichtwahl), photo_ok (nur bei other: am Foto prüfen erlaubt, Vorgabe false = nur vor Ort), if_bad (nur mit "
    f"Soll, Pflicht: rework = nacharbeiten mit rework_max 1–{dc.REWORK_MAX}, block = sperren), sample (nur yesno "
    f"und number: so viele Werte an einem Los, 1–{dc.SAMPLE_MAX}, Vorgabe 1), uses = Womit (höchstens "
    f"{du.USES_MAX}), je article = Objektnummer eines Artikels und quantity = Menge je Stück in der Einheit "
    "des Artikels als Text («0.4») – Pflicht bei Material, weglassen bei einem Betriebsmittel (es wird belegt, "
    "nie verbraucht)")
#: Ein Schritt allein (R86): was ``added_step`` nimmt.
STEP = "Der Schritt als Objekt: " + _STEP_HEAD + _STEP_TAIL + "."

#: Wie der Inhalt aussieht – erzeugt aus den Wahlen oben, für das Feld (Mensch und KI lesen dasselbe).
DESCRIPTION = (
    "Der Inhalt der Fassung als Objekt mit genau diesen Teilen: "
    f"start.pieces ({', '.join(f'{k} = {w}' for k, w in WORDS['pieces'].items())}; "
    "Vorgabe none – new: neue Stücke eines Artikels entstehen beim Anlegen des Auftrags, existing: vorhandene "
    "werden im Auftrag gegriffen, from: der Auftrag nennt beim Anlegen das Gerät und was daraus ausgebaut wird), "
    f"billing ({', '.join(f'{k} = {w}' for k, w in WORDS['billing'].items())}; "
    "die Verrechnung – Pflichtwahl ohne Vorbelegung, fehlt sie, lässt sich die Fassung nicht "
    "freigeben; T2: bei offer beginnt die Arbeit erst mit der Zusage, bei deposit erst mit der "
    "bezahlten Anzahlung; bei none gibt es keine Rechnung), deposit_percent (ganze Zahl 1–100, der "
    "Anteil der Anzahlung in Prozent – Pflicht genau bei deposit, sonst weglassen; vorbelegt in der "
    "Offerte), steps (die Schritte der Reihe nach, je Schritt "
    + _STEP_HEAD + "sometimes (false = immer, true = manchmal – Pflichtwahl ohne Vorbelegung), " + _STEP_TAIL
    + f"; höchstens {STEPS_MAX} Schritte), finish = der Schluss: good "
    f"({', '.join(f'{k} = {w}' for k, w in WORDS['good'].items())}; Pflichtwahl ohne Vorbelegung, wenn der Start "
    "Stücke hat), papers = Liste aus "
    f"{', '.join(f'{k} = {w}' for k, w in WORDS['papers'].items())} (freiwillig; der Lieferschein gehört zu "
    "customer); ein Prüfpunkt Ja/Nein kann paper_if tragen (true/false: fällt die Antwort so aus, verlangt der "
    "Schluss die Konformitätserklärung), ein Prüfpunkt number kann meter tragen (true: er ist der Zählerstand des "
    "Stücks, etwa Betriebsstunden – daraus kommt der Vorschlag für die nächste Prüfung). "
    'Beispiel: {"start": {"pieces": "new"}, "billing": "at_end", "steps": [{"what": "Schweissen", "text": "", '
    '"who": ["Schweissen"], "where": "here", "sometimes": false, "documents": [], "checks": [{"ask": "Naht i. O.?", '
    '"form": "yesno", "expect": true, "by": "other", "photo_ok": false, "if_bad": "rework", "rework_max": 2}], "uses": [{"article": 100000123, "quantity": "0.4"}]}]}.')

#: Der Satz, wenn der Grund fehlt (T1).
NO_REASON = "Eine Freigabe braucht einen Grund."


# ─── Tor T1 «Freigabe» (R21): eine Fassung mit Lücken oder ohne Grund lässt sich nicht freigeben ─

from . import gates  # noqa: E402 – das Gerüst lädt dieses Modul selbst (``gates._MODULES``)


@gates.gate("T1")
def release_problem(content: dict[str, Any], reason: Any) -> Optional[str]:
    """►► **Warum diese Fassung nicht freigegeben werden kann** – die erste Lücke, sonst der
    fehlende Grund; ``None`` = frei (Tor T1, R21). ◄◄"""
    missing = gap_fields(content)
    if missing:
        return gates.Problem(missing[0][1], field=missing[0][0])
    if not str(reason or "").strip():
        return gates.Problem(NO_REASON, field="reason")
    return None


def assert_release(content: dict[str, Any], reason: Any) -> None:
    """Das Tor T1 – wirft ``Invalid`` mit dem Satz von ``release_problem`` (Code ``gate_T1``)."""
    gates.require("T1", content, reason)


# ─── Keine Fassung ohne Änderung (R1 Korrekturen, Inhaber 20.12.2026) ─────────────────────────────

def same_problem(content: dict[str, Any], name: str, last_content: Optional[dict[str, Any]],
                 last_name: Optional[str], last_n: int) -> Optional[str]:
    """►► **Warum diese Fassung nichts Neues ist** – Inhalt (``clean``) und Name gleich wie in der jüngsten
    Fassung ``last_n``; ``None`` = sie ändert etwas (oder es gibt noch keine). ↔ ``assert_changed``. ◄◄"""
    if last_content is None or content != last_content or name != last_name:
        return None
    return f"Nichts geändert – Fassung {last_n} gilt schon so."


def assert_changed(content: dict[str, Any], name: str, last_content: Optional[dict[str, Any]],
                   last_name: Optional[str], last_n: int) -> None:
    """``same_problem`` als Tor – abgewiesen am Feld ``content``."""
    why = same_problem(content, name, last_content, last_name, last_n)
    if why:
        raise Invalid(why, field="content")


# ─── Nur die Unterlagen sind anders (Punkt 10, 25.12.2026) ─────────────────────────────────────────

def only_documents_differ(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """►► **Unterscheiden sich zwei Fassungen höchstens in den Unterlagen ihrer Schritte?** ◄◄ – der ganze Inhalt, beide in
    heutiger Form (``versions.cleaned``). Dann bleibt jede Tatsache am Auftrag wahr: übernehmen geht auch nach dem ersten
    «erledigt», und der Schluss wartet nicht auf den Entscheid."""
    def bare(content: dict[str, Any]) -> dict[str, Any]:
        return {**content, "steps": [{**s, "documents": []} for s in steps(content)]}
    return bare(before) == bare(after)


# ─── Tor T9 an der Vorlage (R22: eine geänderte Prüfung bestätigt eine zweite Person) ───────────────

#: Die Zustände einer Fassung der Vorlage – abgeleitet, nie gespeichert.
VERSION_STATES = {"valid": "gilt", "old": "abgelöst", "waiting": "wartet auf Bestätigung",
                  "skipped": "nie gültig"}


def _walk(nr: str, seen: list[tuple[int, dict[str, Any], bool]]) -> tuple[list[int], dict[int, bool]]:
    """►► **Welche Fassungen galten, und welche brauchen eine zweite Person?** (R22, T9) ◄◄ Verglichen wird mit der
    zuletzt GÜLTIGEN Fassung, nie mit der vorherigen (``checks.changed``): sonst käme eine geänderte Prüfung, die noch
    wartet, mit der nächsten Fassung ohne Bestätigung durch. Abgeleitet, nie gespeichert."""
    counted: list[int] = []
    second: dict[int, bool] = {}
    valid: Optional[dict[str, Any]] = None
    for n, content, confirmed in sorted(seen, key=lambda s: s[0]):
        second[n] = dc.changed(valid, content)
        if gates.check("T9", f"{nr}-{n}", second[n], confirmed) is None:
            counted.append(n)
            valid = content
    return counted, second


def needs_second(nr: str, seen: list[tuple[int, dict[str, Any], bool]]) -> dict[int, bool]:
    """Je Fassung: braucht sie eine zweite Person (sie ändert eine Prüfung gegenüber der zuletzt gültigen)?"""
    return _walk(nr, seen)[1]


def version_states(nr: str, seen: list[tuple[int, dict[str, Any], bool]]) -> dict[int, str]:
    """►►► **Welche Fassung gilt** – ``seen`` = (n, Inhalt, bestätigt) je Fassung. Gültig ist die jüngste, die keine
    zweite Person braucht oder bestätigt ist (dasselbe Tor T9 wie am Artikel, ``article.pending_problem``); jünger
    und unbestätigt: «wartet»; älter und nie gültig: «nie gültig»; sonst «abgelöst». ◄◄◄"""
    counted, _ = _walk(nr, seen)
    current = counted[-1] if counted else None
    return {n: ("valid" if n == current else "old" if n in counted
                else "waiting" if current is None or n > current else "skipped") for n, _, _ in sorted(seen, key=lambda s: s[0])}
