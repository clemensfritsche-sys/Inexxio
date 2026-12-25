"""►►► **Die Rechtstexte – AGB und Datenschutz sind Dokumente der Gesellschaft.** ◄◄◄

**AGB und Datenschutz** sind Pflichtfelder jeder eigenen Gesellschaft (``company.agb`` ·
``company.privacy``): je ein Dokument in der einen Ablage, geändert wird durch ein neues
Dokument im Feld, nie leer. Die Fassung gilt ab ``facts.valid_from`` (sonst ab der
Freigabe). **Angehängt werden sie nirgends** (Inhaber 20.12.2026): die Offerte nennt die Fassung
in einem Satz mit dem Link auf ``/agb`` und hält das Dokument fest (``offers.terms_document_id``). Die Website zeigt die AGB der Gesellschaft zum Land des Besuchers, den
Datenschutz und das Impressum des Betreibers.

``app/assets/legal/<art>/<JJJJ-MM-TT>.md`` ist die **Vorlage**: «Aus Vorlage» an der
Gesellschaft legt daraus ein Dokument an (ein Mensch entscheidet, nie von selbst); das
**Impressum** ist kein Dokument, sondern die Angaben des Betreibers in dieser Vorlage.

**Ein Text für alle**: es gibt keine Teile für Geschäfts- und Endkunden – wo etwas nur für
eine Seite gilt, sagt es der Satz selbst.

Die Datei ist schlichtes Markdown: ``#`` Titel, Absätze davor sind die Einleitung, ``##`` je
Abschnitt, darin Absätze und ``-`` Aufzählungen. **Werte aus dem ERP** stehen als
``{{schlüssel}}`` (``values_of``) und kommen von der Gesellschaft, die das Dokument stellt – sonst
vom Betreiber. Fehlt ein Wert, fällt die Zeile weg; erfunden wird nichts.

**Massgebend ist die deutsche Fassung.** Neben ihr liegt je Sprache eine Übersetzung
(``<JJJJ-MM-TT>.fr.md`` · ``.it.md`` · ``.en.md``), die nur die Website zeigt (``for_visitor``) – und nur, wenn
das geltende Dokument aus genau dieser Vorlage stammt. Eine Übersetzung ist nie ein Dokument und keine Fassung.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Optional

from ..core import clock
from . import address, sites
from ..domain import tongue
from ..domain.errors import Invalid, NotFound
from ..domain.tongue import say

DIR = Path(__file__).resolve().parent.parent / "assets" / "legal"

#: Die Arten – Schlüssel, das grosse Wort auf dem Papier, der Titel.
KINDS: dict[str, tuple[str, str]] = {
    "agb": ("AGB", "Allgemeine Geschäftsbedingungen"),
    "datenschutz": ("Datenschutz", "Datenschutzerklärung"),
    "impressum": ("Impressum", "Impressum"),
}
AGB = "agb"

_SLOT = re.compile(r"\{\{\s*([a-z]+)\s*\}\}")


@dataclass
class Section:
    title: str
    blocks: list[tuple[str, str]] = field(default_factory=list)   # ("p"|"li", Text)


@dataclass
class Text:
    """Eine Fassung eines Rechtstexts – Art, Datum, Einleitung, Abschnitte."""
    kind: str
    valid_from: date
    title: str
    intro: list[str] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    #: In dieser Sprache steht der Text da – die Wörter um ihn herum sagt ``domain/tongue``.
    lang: str = tongue.SOURCE

    @property
    def key(self) -> str:
        return self.valid_from.isoformat()

    @property
    def day(self) -> str:
        """Das Datum, wie es auf dem Papier steht – «01.01.2026»."""
        return clock.day(self.valid_from)

    @property
    def word(self) -> str:
        with tongue.speaking(self.lang):
            return say(KINDS[self.kind][0])

    @property
    def date_label(self) -> str:
        """AGB gelten ab einem Tag; Datenschutz und Impressum haben einen Stand."""
        with tongue.speaking(self.lang):
            return say("Gültig ab") if self.kind == AGB else say("Stand")


def versions(kind: str) -> list[date]:
    """Alle Fassungen einer Art, älteste zuerst – eine Übersetzung (``<Datum>.fr.md``) ist keine."""
    out = []
    for f in (DIR / kind).glob("*.md"):
        try:
            out.append(date.fromisoformat(f.stem))
        except ValueError:
            continue
    return sorted(out)


def page_url(kind: str) -> str:
    """Die Seite eines Rechtstexts auf der Website, in der Sprache des Papiers, das sie nennt: «…/agb», «…/agb?lang=fr»."""
    lang = tongue.current()
    return f"{sites.website_url()}/{kind}" + ("" if lang == tongue.SOURCE else f"?lang={lang}")


def current(kind: str = AGB, on: Optional[date] = None,
            values: Optional[dict[str, str]] = None, lang: Optional[str] = None) -> Optional[Text]:
    """**Die Fassung, die an diesem Tag gilt** – die jüngste, die schon begonnen hat; in ``lang``, wenn es
    sie so gibt."""
    found = template(kind, on)
    if found is None:
        return None
    other = translation(kind, found[0], lang)
    return parse(kind, found[0], fill(other or found[1], values or {}), lang if other else None)


def translation(kind: str, version: Any, lang: Optional[str]) -> Optional[str]:
    """Die Übersetzung **dieser** Fassung – oder ``None`` (Deutsch, unbekannte Sprache, eine ältere Fassung)."""
    if lang == tongue.SOURCE or lang not in tongue.LANGUAGES or version not in versions(kind):
        return None
    path = DIR / kind / f"{version.isoformat()}.{lang}.md"
    return path.read_text(encoding="utf-8") if path.exists() else None


def fill(text: str, values: dict[str, str]) -> str:
    """Setzt die Werte ein; eine Zeile, der ein Wert fehlt, fällt weg."""
    out = []
    for line in text.splitlines():
        keys = _SLOT.findall(line)
        if any(not (values.get(k) or "").strip() for k in keys):
            continue
        out.append(_SLOT.sub(lambda m: values[m.group(1)].strip(), line))
    return "\n".join(out)


def parse(kind: str, valid_from: date, text: str, lang: Optional[str] = None) -> Text:
    """Markdown in Einleitung und Abschnitte – nur die Formen, die die Dateien kennen."""
    doc = Text(kind=kind, valid_from=valid_from, title=KINDS[kind][1], lang=lang or tongue.SOURCE)
    section: Optional[Section] = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            section = Section(line[3:].strip())
            doc.sections.append(section)
        elif line.startswith("# "):
            doc.title = line[2:].strip()
        elif section is None:
            doc.intro.append(line)
        else:
            section.blocks.append(("li", line[2:].strip()) if line.startswith("- ")
                                  else ("p", line))
    return doc


def values_of(company: Any) -> dict[str, str]:
    """**Die Werte einer Gesellschaft** für ``{{…}}`` – aus dem ERP, eine Stelle."""
    if company is None:
        return {}
    seat = address.of_company(company)

    def clean(v: Any) -> str:
        v = (str(v) if v is not None else "").strip()
        return "" if v == "—" else v

    return {
        "firma": clean(sites.legal_name(company)),
        "strasse": clean(seat.get("street1")),
        "plz": clean(seat.get("zip")),
        "ort": clean(seat.get("city")),
        "telefon": clean(getattr(company, "phone", None)),
        "email": clean(getattr(company, "email", None)),
        "uid": clean(_uid(company)),
    }


def sender_line(values: dict[str, str]) -> list[str]:
    """Der Absender in der Fusszeile – Name, Sitz, MWST-Nummer; die Vorlage trennt die Teile
    (``a4.joined``)."""
    place = " ".join(x for x in (values.get("plz"), values.get("ort")) if x)
    return [x for x in (values.get("firma"), values.get("strasse"), place, values.get("uid")) if x]


def _uid(company: Any) -> str:
    return sites.uid_of(company) or ""



# ---------------------------------------------------------------------------
# Die Dokumente einer Gesellschaft
# ---------------------------------------------------------------------------

#: Welche Art in welchem Pflichtfeld der Gesellschaft steht. Das Impressum hat keins.
FIELD_OF = {AGB: "company.agb", "datenschutz": "company.privacy"}
MARKDOWN = "text/markdown"


def document_of(db, company: Any, kind: str):
    """Das Dokument im Pflichtfeld einer Gesellschaft – oder ``None``."""
    from . import documents
    if company is None or kind not in FIELD_OF or not getattr(company, "object_id", None):
        return None
    return documents.field_document(db, company.object_id, FIELD_OF[kind])


def valid_from_of(doc: Any) -> date:
    """Ab wann eine Fassung gilt – so, wie sie freigegeben wurde."""
    try:
        return date.fromisoformat(str((doc.facts or {}).get("valid_from")))
    except ValueError:
        return clock.local_day(doc.created_at)


def template_day(doc: Any) -> Optional[date]:
    """Aus welcher Vorlage ein Dokument stammt (``facts.template``) – ``None``: aus keiner."""
    try:
        return date.fromisoformat(str((doc.facts or {}).get("template")))
    except ValueError:
        return None


def text_of(db, company: Any, kind: str = AGB, lang: Optional[str] = None) -> Optional[Text]:
    """►►► **Der Rechtstext einer Gesellschaft** – mit ihren Werten eingesetzt. ◄◄◄

    Ein Text aus der Vorlage (Markdown) wird Seite für Seite gesetzt; eine andere Datei (ein
    PDF) nennt sich mit ihrer Nummer – angehängt wird, was sich setzen lässt. ``lang``: die Übersetzung
    der Vorlage, aus der das Dokument stammt; gibt es sie nicht, der deutsche Text."""
    from . import documents, objects
    doc = document_of(db, company, kind)
    if doc is None:
        return None
    day = valid_from_of(doc)
    raw = documents.raw_of(db, doc)
    if doc.mime == MARKDOWN and raw is not None:
        other = translation(kind, template_day(doc), lang)
        return parse(kind, day, fill(other or raw.decode("utf-8", "replace"), values_of(company)),
                     lang if other else None)
    text = Text(kind=kind, valid_from=day, title=KINDS[kind][1])
    text.intro.append(f"Es gilt das Dokument {objects.obj_nr(doc.object_id)} "
                      f"«{doc.name}» in der Fassung vom {text.day}.")
    return text


def from_template(db, company: Any, kind: str, actor: Any):
    """**«Aus Vorlage»** – ein Mensch übernimmt die Vorlage als Dokument seiner Gesellschaft
    (``company.agb`` · ``company.privacy``). Gilt ab heute."""
    from . import fields
    if kind not in FIELD_OF:
        raise Invalid(f"Eine Vorlage «{kind}» gibt es nicht.")
    found = template(kind)
    if found is None:
        raise NotFound(f"Die Vorlage «{kind}» ist nicht hinterlegt.")
    doc = _file_template(db, company, kind, found, clock.today(), actor)
    return fields.apply(db, actor=actor, doc=doc, object_id=company.object_id, part=None,
                        field=FIELD_OF[kind])


def template(kind: str, on: Optional[date] = None) -> Optional[tuple[date, str]]:
    """Die Vorlage, wie sie an einem Tag gilt – Datum und roher Text (mit ``{{…}}``)."""
    day = on or clock.today()
    valid = [d for d in versions(kind) if d <= day]
    if not valid:
        return None
    return valid[-1], (DIR / kind / f"{valid[-1].isoformat()}.md").read_text(encoding="utf-8")


def _file_template(db, company: Any, kind: str, found: tuple[date, str], valid: date,
                   actor: Any):
    """Die Vorlage als Dokument – dieselbe Vorlage ist dasselbe Dokument (Regel 1), auch für
    zwei Gesellschaften; die Werte setzt erst das Papier ein."""
    from . import documents
    word = KINDS[kind][0]
    doc, _ = documents.file(
        db, raw=found[1].encode("utf-8"), filename=f"{word}.md", mime=MARKDOWN, art=word,
        name=f"Vorlage vom {clock.day(found[0])}", source="compose", refs=[],
        actor=actor, facts={"kind": kind, "valid_from": valid.isoformat(),
                            "template": found[0].isoformat()})
    return doc


def for_visitor(db, kind: str, country: Optional[str],
                lang: Optional[str] = None) -> tuple[Optional[Text], Optional[str], dict[str, str]]:
    """►►► **Was die Website zeigt** – ``(Text, Datei-Link, Werte)``. ◄◄◄ Die AGB der
    Gesellschaft zum Land des Besuchers (``sites.company_for_country``), Datenschutz und
    Impressum des Betreibers. Ein Text aus der Vorlage wird gesetzt; eine andere Datei (PDF)
    zeigt die Seite, wie sie ist. In der Sprache des Besuchers (``lang``), wenn es sie so gibt
    (``translation``), sonst deutsch."""
    from . import documents
    company = (sites.company_for_country(db, country) if kind == AGB
               else sites.find_operator(db))
    values = values_of(company)
    if kind not in FIELD_OF:
        return current(kind, values=values, lang=lang), None, values
    owner = company if document_of(db, company, kind) is not None else sites.find_operator(db)
    doc = document_of(db, owner, kind)
    if doc is None:
        return None, None, values
    if doc.mime == MARKDOWN:
        return text_of(db, owner, kind, lang), None, values_of(owner)
    return None, documents.file_url(db, doc), values


def _company_of(db, doc: Any) -> Any:
    """Die Gesellschaft, in deren Feld das Dokument steht oder zuletzt stand; der Betreiber geht vor (zwei Gesellschaften
    mit derselben Vorlage tragen dasselbe Dokument) und gilt, wo es in keinem steht."""
    from ..models import CompanySettings, DocumentRef
    found = (db.query(CompanySettings)
             .join(DocumentRef, DocumentRef.object_id == CompanySettings.object_id)
             .filter(DocumentRef.document_id == doc.id, DocumentRef.field.in_(tuple(FIELD_OF.values())))
             .order_by(DocumentRef.is_active.desc(), DocumentRef.id.desc()).all())
    house = sites.find_operator(db)
    return house if not found or (house is not None and house.id in {c.id for c in found}) else found[0]


def name_of(doc: Any) -> Optional[str]:
    """Wie ein Rechtstext nach aussen heisst, hinter seiner Art – «gültig ab 24.12.2026» (AGB), «Stand 24.12.2026»;
    ``None``: das Dokument ist keiner. «Vorlage vom …» sagt nur uns etwas."""
    kind = (doc.facts or {}).get("kind")
    if doc.mime != MARKDOWN or kind not in KINDS:
        return None
    return f"{'gültig ab' if kind == AGB else 'Stand'} {clock.day(valid_from_of(doc))}"


def html_of(db, doc: Any) -> Optional[str]:
    """►► **Ein Rechtstext aus der Vorlage (Markdown), gesetzt wie auf der Website** ◄◄ – mit den Angaben seiner
    Gesellschaft. So geht er überall hinaus (ERP, Link, PDF), nie als Textdatei. ``None``: das Dokument ist keiner."""
    from . import a4, documents
    kind = (doc.facts or {}).get("kind")
    raw = documents.raw_of(db, doc) if doc.mime == MARKDOWN and kind in KINDS else None
    if raw is None:
        return None
    values = values_of(_company_of(db, doc))
    text = parse(kind, valid_from_of(doc), fill(raw.decode("utf-8", "replace"), values))
    return a4.standalone(text, sender=sender_line(values))


def outdated(db, company: Any, kind: str) -> Optional[date]:
    """►► **Gilt eine neuere Vorlage als die im Pflichtfeld?** – ihr Datum, oder ``None``. ◄◄ Nur für ein
    Dokument, das selbst aus der Vorlage stammt (``facts.template``); ein eigenes (PDF) wählt der Mensch."""
    doc = document_of(db, company, kind)
    found = template(kind)
    if doc is None or found is None:
        return None
    had = template_day(doc)
    return found[0] if had is not None and found[0] > had else None


def offered(db, company: Any, kind: str) -> Optional[date]:
    """►► **Welche Vorlage lässt sich übernehmen?** – ihr Datum, oder ``None``. ◄◄ Wie ``outdated``, und dazu
    an einem eigenen Dokument (PDF): der Knopf steht da, eine Aufgabe wird daraus nicht."""
    doc = document_of(db, company, kind)
    found = template(kind)
    if doc is None or found is None:
        return None
    return found[0] if template_day(doc) is None else outdated(db, company, kind)


def adopt_templates(db) -> int:
    """►►► **Die Vorlagen einmal als Dokumente** – beim Start (``main.lifespan``). ◄◄◄ Gibt es
    noch nirgends ein Rechtstext-Feld (eine frische Datenbank), wird die Vorlage das Dokument
    jeder eigenen Gesellschaft; danach nie wieder (eine neue Gesellschaft wählt selbst,
    «Aus Vorlage»). Gibt zurück, wie viele Felder gesetzt wurden."""
    from ..models import CompanySettings, DocumentRef
    from . import documents
    if (db.query(DocumentRef.id).filter(DocumentRef.field.in_(tuple(FIELD_OF.values())))
            .first() is not None):
        return 0
    own = (db.query(CompanySettings).filter(CompanySettings.is_own.is_(True),
                                            CompanySettings.is_active.is_(True)).all())
    count = 0
    for kind, field_key in FIELD_OF.items():
        found = template(kind)
        if found is None:
            continue
        for company in own:
            if not company.object_id:
                continue
            doc = _file_template(db, company, kind, found, found[0], None)
            documents.set_field(db, document_object_id=doc.object_id,
                                object_id=company.object_id, part=None, field=field_key)
            count += 1
    db.flush()
    return count
