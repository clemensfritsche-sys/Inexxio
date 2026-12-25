"""►► **Die Rechtstexte in vier Sprachen** (``services/legal``): massgebend ist das deutsche Dokument, die Website
zeigt die Übersetzung nur zur Fassung, aus der es stammt. ◄◄"""

import re
from collections import Counter
from datetime import date

import pytest

from app.domain import tongue
from app.domain import withdrawal as dw
from app.services import a4, documents, legal, offers, sites
from tests.factories import new_firm
from tests.test_offerte_schluss import db, http, staff  # noqa: F401

OTHERS = [lang for lang in tongue.LANGUAGES if lang != tongue.SOURCE]
#: Ab dieser Fassung gibt es jeden Text in jeder Sprache.
FIRST = date(2026, 12, 24)
NEW = [(kind, day) for kind in legal.KINDS for day in legal.versions(kind) if day >= FIRST]


def _shape(kind: str, day: date, raw: str) -> list:
    """Der Aufbau: je Abschnitt seine Nummer und je Block die Art und die Platzhalter – ohne die Wörter."""
    text = legal.parse(kind, day, raw)

    def slots(s: str) -> list:
        return sorted(legal._SLOT.findall(s))
    return [[("intro", slots(p)) for p in text.intro]] + [
        [re.match(r"\d*", s.title)[0], *((k, slots(t)) for k, t in s.blocks)] for s in text.sections]


def test_every_kind_has_the_new_version():
    assert {k for k, _ in NEW} == set(legal.KINDS)


@pytest.mark.parametrize("lang", OTHERS)
@pytest.mark.parametrize("kind, day", NEW)
def test_a_translation_has_the_same_shape(kind, day, lang):
    """Gleich viele Abschnitte, Absätze und Punkte, dieselben Platzhalter an derselben Stelle."""
    german = (legal.DIR / kind / f"{day}.md").read_text(encoding="utf-8")
    other = legal.translation(kind, day, lang)
    assert other, f"{kind} {day}: {lang} fehlt"
    assert _shape(kind, day, other) == _shape(kind, day, german)
    assert Counter(re.findall(r"\{\{.*?\}\}", other)) == Counter(re.findall(r"\{\{.*?\}\}", german))
    assert "·" not in other and "ß" not in other


def test_a_missing_paragraph_changes_the_shape():
    """Gegenprobe: ein fehlender Absatz und ein falscher Platzhalter fallen auf."""
    raw = "# T\n\nE\n\n## 1. A\n\nx {{firma}}\n\n- y\n"
    assert _shape("agb", FIRST, raw) != _shape("agb", FIRST, raw.replace("- y\n", ""))
    assert _shape("agb", FIRST, raw) != _shape("agb", FIRST, raw.replace("{{firma}}", "{{ort}}"))


def test_a_translation_is_no_version(tmp_path, monkeypatch):
    (tmp_path / "agb").mkdir()
    for name in ("2026-12-24.md", "2026-12-24.fr.md"):
        (tmp_path / "agb" / name).write_text("# T", encoding="utf-8")
    monkeypatch.setattr(legal, "DIR", tmp_path)
    assert legal.versions("agb") == [FIRST]


def _own(db, day, facts):  # noqa: F811
    """Die AGB des Betreibers: die Vorlage von ``day``, mit diesen Angaben."""
    house = sites.find_operator(db)
    raw = legal.template("agb", day)[1] + ("" if facts else "\nEigener Satz.\n")
    doc, _ = documents.file(db, raw=raw.encode("utf-8"), filename="AGB.md", mime=legal.MARKDOWN, art="AGB",
                            name="AGB", source="compose", refs=[], actor=None, facts=facts)
    documents.set_field(db, document_object_id=doc.object_id, object_id=house.object_id, part=None, field="company.agb")
    return doc


def _get(http, kind, lang):  # noqa: F811
    return http.get(f"/api/v1/public/legal/{kind}", params={"country": "CH", **({"lang": lang} if lang else {})}).json()


def test_the_page_speaks_the_language_of_the_visitor(db, http):  # noqa: F811
    """Die Übersetzung mit ihrem Titel und ihren Wörtern; Deutsch und Unbekanntes sind deutsch."""
    _own(db, FIRST, {"template": FIRST.isoformat(), "valid_from": FIRST.isoformat()})
    for kind in ("agb", "impressum"):
        for lang in OTHERS:
            out = _get(http, kind, lang)
            assert out["lang"] == lang and out["word"] == tongue.book(lang)[legal.KINDS[kind][0]]
            assert f'<html lang="{lang}">' in out["html"] and "Seite 1 von" not in out["html"]
        for lang in (None, "de", "xx", "../agb/2026-12-24.fr"):
            out = _get(http, kind, lang)
            assert out["lang"] == "de" and "Seite 1 von" in out["html"]


@pytest.mark.parametrize("facts, day", [({"template": "2026-11-28"}, date(2026, 11, 28)), ({}, FIRST)])
def test_another_text_stays_german(db, http, facts, day):  # noqa: F811
    """Ein Dokument aus einer älteren Vorlage oder ein eigener Text: die neue Übersetzung gehört nicht dazu."""
    _own(db, day, facts)
    assert _get(http, "agb", "fr")["lang"] == "de"


def test_the_offer_names_the_limit_of_liability_only_with_our_agb(db):  # noqa: F811
    """Ziffer 13 ist die Haftung in jeder Fassung der Vorlage; ein eigenes Dokument kann anders zählen."""
    for day in legal.versions("agb"):
        raw = (legal.DIR / "agb" / f"{day}.md").read_text(encoding="utf-8")
        assert "\n## 13. Haftung\n" in raw, day
    ours = a4._agb_line(offers.agb_of(_own(db, FIRST, {"template": FIRST.isoformat()})))
    assert "Unsere Haftung ist begrenzt (AGB Ziffer 13)." in ours
    assert "Haftung" not in a4._agb_line(offers.agb_of(_own(db, FIRST, {})))


def test_the_new_agb_name_the_button_of_the_withdrawal():
    """Damit beginnt die kurze Frist (``withdrawal._informed``); die Fassungen davor behalten die lange."""
    named = {day for day in legal.versions("agb")
             if dw.BUTTON in (legal.DIR / "agb" / f"{day}.md").read_text(encoding="utf-8")}
    assert named == {d for d in legal.versions("agb") if d >= FIRST}


def test_the_paper_names_the_company_of_the_field(db):  # noqa: F811
    """Bug-Form: die AGB einer zweiten Gesellschaft trugen im ERP und im PDF die Angaben des Betreibers."""
    house, other = sites.find_operator(db), new_firm(db, own=True, name="Zweite Kranbau")
    assert other.id != house.id
    doc = _own(db, FIRST, {"kind": "agb", "template": FIRST.isoformat()})
    assert sites.legal_name(house) in legal.html_of(db, doc)
    documents.set_field(db, document_object_id=doc.object_id, object_id=other.object_id, part=None, field="company.agb")
    assert sites.legal_name(house) in legal.html_of(db, doc), "dasselbe Dokument bei beiden: der Betreiber geht vor"
    theirs, _ = documents.file(db, raw=legal.template("agb", FIRST)[1].encode() + b"\nNur dort.\n", filename="AGB.md",
                               mime=legal.MARKDOWN, art="AGB", name="AGB", source="compose", refs=[], actor=None,
                               facts={"kind": "agb"})
    documents.set_field(db, document_object_id=theirs.object_id, object_id=other.object_id, part=None, field="company.agb")
    assert "Zweite Kranbau" in legal.html_of(db, theirs)
