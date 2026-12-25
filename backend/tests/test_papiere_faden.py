"""►►► **Die Papiere des Geldes – AGB, roter Faden, Trenner, Namen, Betreff** (Inhaber 20.12.2026). ◄◄◄

* **AGB nur in der Offerte**, als ein Satz mit Fassung und Link – keine angehängten AGB-Seiten; Rechnung,
  Anzahlungs-, Teil-, Schlussrechnung und Quittung nennen keine AGB. Die Offerte hält das AGB-Dokument fest
  (``offers.terms_document_id``), die Zusage sagt, welche Fassung galt.
* **Der Kopf** (B1, 20.12.2026): über der Haarlinie nur das Wort und «Nr. | Datum»; **der rote Faden**
  («Auftrag …», wo es einen gibt der Bezug) zuoberst fett in den Fakten, darunter eine feine Linie; auf der
  Folgeseite des Zahlteils «Nr. | Datum | Auftrag …».
* **Der Titel** (B2): jede Art einer Rechnung heisst gross «Rechnung», die Art steht als fette erste Zeile;
  der Betreff der Mail ebenso «Rechnung <Nr>».
* **Kein Punkt «·»** im Kopf, in der Fusszeile, im Namen des Dokuments und im Betreff der Mail.

Je Regel die Gegenprobe: ein Wächter, der nie anschlägt, ist von einem kaputten nicht zu unterscheiden."""

from __future__ import annotations

import re
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.core import clock
from app.core.actor import act
from app.models import Document, MailLink, Message, MoneyEvent
from app.schemas.communication import MessageIn
from app.schemas.money import PartIn, ServiceIn
from app.services import a4, communication, invoices, legal, objects, offers, payments, sites
from tests.test_geld import _channel
from tests.factories import house, new_person
from tests.runner import session
from tests.test_offerte_schluss import _accept, _order, _voucher

D = Decimal


@pytest.fixture
def db():
    s = session()
    house(s)
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture
def staff(db):
    who = new_person(db, "admin", first_name="Rita", last_name="Beispiel")
    act(db, "person", who.object_id, "test")
    return who


def _head(html: str) -> str:
    """Der Kopf der ersten Seite – vom Wort bis zur Haarlinie darunter."""
    return html.split('<p class="meta num">', 1)[1].split("</p>", 1)[0]


def _foot(html: str) -> str:
    return html.split('<div class="foot">', 1)[1].split("</div></div>", 1)[0]


def _text(html: str) -> str:
    """Was auf dem Papier zu lesen ist – ohne Schrift und Logo (base64 enthält jedes Wort zufällig)."""
    return re.sub(r"<[^>]+>", " ", html.split("<body>", 1)[1])


def _sheets(html: str) -> int:
    return len(re.findall(r'<section class="sheet', html))


def _agb(db):
    company = sites.find_operator(db)
    return legal.document_of(db, company, legal.AGB)


def test_the_offer_names_its_agb_in_one_sentence_with_a_link_and_keeps_them(db, staff):
    """Die Offerte: EIN Blatt (keine AGB-Seiten), der Satz mit Fassung und ``/agb``; die Offerte hält das
    AGB-Dokument fest, die Zusage zeigt die Fassung, das Ereignis ``money.accepted`` nennt sie.
    Gegenprobe: das Papier aus der alten Vorlage (AGB angehängt) hätte mehr als ein Blatt."""
    agb = _agb(db)
    order = _order(db, staff, before="offer")
    offer, doc = offers.release(db, staff, order.object_id, None)
    from app.services import documents
    html = documents.raw_of(db, doc).decode()
    day = clock.day(legal.valid_from_of(agb))
    assert _sheets(html) == 1, "keine angehängten AGB-Seiten"
    assert f"Allgemeinen Geschäftsbedingungen (Fassung vom {day})" in html
    assert f'href="{sites.website_url()}/agb"' in html
    assert offer.terms_document_id == agb.id
    _accept(db, staff, order)
    out = offers._acceptance_out(db, _voucher(db, order))
    assert out["agb_object_id"] == agb.object_id and out["agb_valid_from"] == legal.valid_from_of(agb)
    event = db.execute(text("SELECT payload FROM log WHERE event = 'money.accepted' AND object_id = :o"),
                       {"o": order.object_id}).scalar()
    assert event is not None and event["agb"] == agb.object_id


def test_the_agb_of_an_offer_can_be_replaced_but_never_deleted(db, staff):
    """Bug-Form: die abgelöste Fassung hing nirgends mehr und liess sich löschen – mit ihr der Beleg, was galt.
    Gegenprobe: ohne Offerte lässt sie sich löschen."""
    from app.services import documents
    agb = _agb(db)
    house = sites.find_operator(db)

    def replaced(n):
        new, _ = documents.file(db, raw=f"# AGB\n\n{n}\n".encode(), filename="AGB.md", mime=legal.MARKDOWN, art="AGB",
                                name="AGB", source="compose", refs=[], actor=None, facts={"kind": "agb"})
        documents.set_field(db, document_object_id=new.object_id, object_id=house.object_id, part=None, field="company.agb")
        return new
    offers.release(db, staff, _order(db, staff, before="offer").object_id, None)
    second = replaced("zwei")
    assert "Offerte" in documents.delete_problem(db, agb)
    replaced("drei")
    assert documents.delete_problem(db, second) is None
    # Gegenprobe: dieselbe Seite mit vier Absätzen mehr bricht – die Zählung der Blätter ist echt.
    two = a4.written(a4.Writing(word="AGB", title="x", day="1", intro=["Satz. " * 400] * 4),
                     sender="x", signers=[])
    assert _sheets(two) > 1


def test_no_invoice_paper_mentions_agb(db, staff):
    """Anzahlungs-, Teil-, Schlussrechnung und die Rechnung allein: kein AGB-Satz, kein AGB-Blatt.
    Gegenprobe: das Offertpapier desselben Auftrags nennt sie."""
    order = _order(db, staff, before="offer")
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    seen = []
    for kind in ("deposit", "partial"):
        p = invoices._part_draft(db, order.object_id, kind, PartIn(percent=10))
        seen.append(invoices.part_paper(db, p, None))
        invoices.part_release(db, staff, order.object_id, kind, PartIn(percent=10))
    seen.append(invoices.preview(db, order.object_id, ServiceIn())["html"])
    for html in seen:
        assert "Geschäftsbedingungen" not in _text(html) and "AGB" not in _text(html)
        assert _sheets(html) <= 2, "höchstens der Zahlteil auf eigener Seite"
    other = _order(db, staff)
    assert "Geschäftsbedingungen" not in _text(invoices.preview(db, other.object_id, ServiceIn())["html"])
    offer_html = offers.preview(db, _order(db, staff, before="offer").object_id, None)["html"]
    assert "Geschäftsbedingungen" in _text(offer_html), "Gegenprobe"


def _facts(html: str) -> str:
    """Das Feld rechts neben der Anschrift auf der ersten Seite."""
    return html.split('<div class="facts">', 1)[1].split("</div>", 1)[0]


def _word(html: str) -> str:
    return re.search(r'<div class="word"[^>]*>([^<]*)</div>', html).group(1)


def test_every_paper_names_its_order_at_the_top_of_its_facts_without_a_dot(db, staff):
    """B1: über der Haarlinie nur «Nr. | Datum»; zuoberst in den Fakten fett «Auftrag <Nr>» (bei der Anzahlung
    dazu die Offerte), dann eine feine Linie, dann die übrigen Fakten; die Fusszeile ohne «·».
    Gegenprobe: ein Papier ohne Bezug hat keine Zeile des Fadens und keine Linie."""
    order = _order(db, staff, before="offer")
    offer, _doc = offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    nr = objects.obj_nr(order.object_id)
    offer_nr = offers.number_of(db, offer.id)
    p = invoices._part_draft(db, order.object_id, "deposit", PartIn(percent=10))
    papers = {"Offerte": offers.preview(db, _order(db, staff, before="offer").object_id, None)["html"],
              "Anzahlung": invoices.part_paper(db, p, "100000999"),
              "Rechnung": invoices.preview(db, order.object_id, ServiceIn())["html"]}
    for name, html in papers.items():
        head = _head(html)
        assert "·" not in head and a4.SEP in head, name
        assert "Auftrag" not in head, name
        facts = _facts(html)
        assert re.match(r'<span class="ref">Auftrag</span><span class="ref num">\d{9}</span>', facts), name
        assert '<span class="refline"></span><span class="lbl">' in facts, name
        assert "·" not in _foot(html) and a4.SEP in _foot(html), name
    assert (f'<span class="ref">Auftrag</span><span class="ref num">{nr}</span>'
            f'<span class="ref">Offerte</span><span class="ref num">{offer_nr}</span><span class="refline">'
            in _facts(papers["Anzahlung"]))
    assert _head(papers["Anzahlung"]).startswith(f"Nr. 100000999{a4.SEP}")
    bare = a4.render(a4.Doc(word="Rechnung", number="1", to=[], facts=[("Zahlbar bis", "1.2.2027")],
                            day="1.1.2027"))
    assert 'class="ref' not in bare


def test_the_slip_page_names_the_order_beside_number_and_date():
    """B1: steht der Zahlteil auf einer eigenen Seite, trägt ihr Kopf «Nr. | Datum | Auftrag <Nr>».
    Gegenprobe: die erste Seite trägt den Auftrag nicht im Kopf."""
    slip = a4.Payslip(iban="CH00", creditor=["x"], debtor=[], reference="", currency="CHF", amount="1.00",
                      info="", qr_svg="")
    many = [a4.Line(qty="1", name=f"Position {i}", price="1.00", amount="1.00") for i in range(12)]
    html = a4.render(a4.Doc(word="Rechnung", number="100000999", to=["A"], facts=[("Zahlbar bis", "1")],
                            day="1.1.2027", refs=[("Auftrag", "100000206")], lines=many, total="12.00",
                            payslip=slip))
    heads = re.findall(r'<p class="meta num">(.*?)</p>', html)
    assert len(heads) == 2
    assert heads[1] == f"Nr. 100000999{a4.SEP}1.1.2027{a4.SEP}Auftrag 100000206"
    assert "Auftrag" not in heads[0]


def test_every_kind_of_invoice_is_called_rechnung_with_its_kind_as_first_line(db, staff):
    """B2: Anzahlungs-, Teil- und Schlussrechnung heissen gross «Rechnung»; die Art steht fett als erste Zeile
    («Anzahlung 10 % auf das Total …», «Teilrechnung …», «Schlussrechnung – abzüglich …»); das ERP behält die
    Art (``Document.art``). Gegenprobe: Offerte und Quittung behalten ihr Wort, die Rechnung allein hat keine
    erste Zeile."""
    order = _order(db, staff, before="offer")
    offers.release(db, staff, order.object_id, None)
    _accept(db, staff, order)
    seen = {}
    for kind in ("deposit", "partial"):
        p = invoices._part_draft(db, order.object_id, kind, PartIn(percent=10))
        seen[kind] = invoices.part_paper(db, p, None)
        _event, doc = invoices.part_release(db, staff, order.object_id, kind, PartIn(percent=10))
        assert doc.art == {"deposit": "Anzahlungsrechnung", "partial": "Teilrechnung"}[kind]
    seen["final"] = invoices.preview(db, order.object_id, ServiceIn())["html"]
    for kind, html in seen.items():
        assert _word(html) == "Rechnung", kind
    assert '<p class="lead">Anzahlung 10 % auf das Total von CHF' in seen["deposit"]
    assert '<p class="lead">Teilrechnung 10 % auf das Total von CHF' in seen["partial"]
    assert re.search(r'<p class="lead">Schlussrechnung – abzüglich Anzahlungsrechnung \d{9}, Teilrechnung '
                     r'\d{9}</p>', seen["final"])
    plain = invoices.preview(db, _order(db, staff).object_id, ServiceIn())["html"]
    assert _word(plain) == "Rechnung" and 'class="lead"' not in plain
    offer_html = offers.preview(db, _order(db, staff, before="offer").object_id, None)["html"]
    assert _word(offer_html) == "Offerte"


def test_the_name_and_the_mail_subject_are_word_and_number(db, staff):
    """Name des Dokuments «Rechnung 100000207 <Name>», Betreff der Mail «Rechnung 100000207» – auch
    wenn im Entwurf etwas anderes getippt stand; Quittung ebenso «Quittung <Nr> <Name>»."""
    order = _order(db, staff)
    msg = communication.create(db, MessageIn(
        channel=_channel(db, staff), to=[order.party_object_id], subject="Rechnung.test123",
        body="Anbei.", invoice={"order": order.object_id}), staff)
    ev = db.query(MoneyEvent).filter(MoneyEvent.voucher_id == _voucher(db, order).id).one()
    doc = db.get(Document, ev.document_id)
    number = objects.obj_nr(doc.object_id)
    assert msg.subject == f"Rechnung {number}"
    assert doc.name.startswith(f"Rechnung {number} ") and "·" not in doc.name
    # B2: auch eine Anzahlungsrechnung heisst im Betreff «Rechnung <Nr>» – das ERP behält die Art.
    from app.services import sending
    early_doc = Document(object_id=100000555, art="Anzahlungsrechnung", name="x", mime="text/html", source="invoice")
    assert sending.paper_subject(early_doc) == "Rechnung 100000555"
    assert sending.paper_subject(Document(object_id=100000556, art="Offerte", name="x", mime="text/html",
                                          source="invoice")) == "Offerte 100000556"
    assert db.query(MailLink).filter(MailLink.message_id == msg.id).count() == 1
    # Quittung: eine Vorauszahlung vor jeder Rechnung.
    early = _order(db, staff)
    paid = payments.record(db, staff, _voucher(db, early), day=clock.today(), amount=D("100.00"),
                           method="bank")
    receipt = db.get(Document, paid.document_id)
    assert receipt.name.startswith(f"Quittung {objects.obj_nr(receipt.object_id)} ")
    assert "·" not in receipt.name
    # Gegenprobe: eine gewöhnliche Mail behält ihren Betreff.
    plain = communication.create(db, MessageIn(
        channel=_channel(db, staff), to=[order.party_object_id], subject="Frage zum Termin",
        body="Passt der Montag?"), staff)
    assert db.get(Message, plain.id).subject == "Frage zum Termin"


def test_signature_blocks_and_the_number_of_a_written_paper_use_the_stroke():
    """Über den Unterschriften und an der Nummer eines verfassten Papiers derselbe Strich – kein «·»."""
    html = a4.written(a4.Writing(word="Vertrag", title="Vertrag", day="20.12.2026", intro=["x"]),
                      sender=["Inexxio AG", "9430 St. Margrethen"],
                      signers=[a4.Sign(object_id=100000001, name="Hans Muster", party="Auftraggeber",
                                       firm="Muster AG", function="Inhaber")])
    who = html.split('<div class="who">', 1)[1].split("</div>", 1)[0]
    assert who == f"Auftraggeber{a4.SEP}Muster AG"
    assert "·" not in html.split("<body>", 1)[1]
    from app.services import signing
    shown = signing.signed_html(html, [], number=100000149)
    assert f"Nr. 100000149{a4.SEP}20.12.2026" in shown
