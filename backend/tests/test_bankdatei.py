"""►►► **Die Bankdatei (E3)** – camt.054/camt.053 lesen, Gutschriften den Rechnungen zuordnen, buchen
(Soll ``docs/konzept/neubau/e3-geld-herein.md`` «Bankdatei»; ``domain/camt``, ``services/bank_file``). ◄◄◄

Je Regel ein Test und eine Gegenprobe. Die Dateien sind gebaut wie die einer Schweizer Bank
(camt.054.001.08 bzw. camt.053.001.08, Gutschriften mit QR-Referenz und SCOR)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core import clock
from app.core.actor import act
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import camt
from app.domain import competences as comp
from app.domain.errors import Forbidden, Invalid, TooLarge
from app.main import app
from app.models import Document, DocumentRef, MoneyEvent
from app.schemas.money import ServiceIn
from app.services import bank_file, invoices, objects, payments, qrbill, sites
from app.services import money as beleg
from tests.factories import house, new_firm, new_person
from tests.runner import session
from tests.test_geld import line, make_order

D = Decimal
NS054 = "urn:iso:std:iso:20022:tech:xsd:camt.054.001.08"
NS053 = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"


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
    who = new_person(db, "admin", first_name="Clemens", last_name="Fritsche")
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture
def company(db):
    return sites.find_operator(db).object_id


def _invoice(db, staff, price="320.00"):
    """Ein Auftrag mit Rechnung (3 × price + MWST) – Beleg und Nummer des Rechnungspapiers."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line(quantity="3", price=price))
    invoices.release(db, staff, order.object_id, ServiceIn())
    voucher = beleg.voucher_of(db, order)
    return voucher, bank_file._invoice_of(db, voucher)


def _qrr(nr: int) -> str:
    """Eine QR-Referenz (27 Ziffern) mit der Rechnungsnummer vor der Prüfziffer."""
    body = f"{nr:09d}".rjust(26, "0")
    table, carry = (0, 9, 4, 6, 8, 2, 7, 1, 3, 5), 0
    for c in body:
        carry = table[(carry + int(c)) % 10]
    return body + str((10 - carry) % 10)


def _tx(amount, ref=None, *, ccy="CHF", acct_ref=None, name="Muster AG", kind="QRR"):
    refs = f"<Refs><AcctSvcrRef>{acct_ref}</AcctSvcrRef></Refs>" if acct_ref else ""
    rmt = (f"<RmtInf><Strd><CdtrRefInf><Tp><CdOrPrtry><Prtry>{kind}</Prtry></CdOrPrtry></Tp>"
           f"<Ref>{ref}</Ref></CdtrRefInf></Strd></RmtInf>") if ref else ""
    return (f"<TxDtls>{refs}<Amt Ccy=\"{ccy}\">{amount}</Amt><CdtDbtInd>CRDT</CdtDbtInd>"
            f"<RltdPties><Dbtr><Pty><Nm>{name}</Nm></Pty></Dbtr></RltdPties>{rmt}</TxDtls>")


def _entry(total, txs, *, ind="CRDT", ccy="CHF", ref="ENTRY-1", day=None, val=True):
    day = day or clock.today()
    when = f"<ValDt><Dt>{day.isoformat()}</Dt></ValDt>" if val else ""
    return (f"<Ntry><NtryRef>N-{ref}</NtryRef><Amt Ccy=\"{ccy}\">{total}</Amt><CdtDbtInd>{ind}</CdtDbtInd>"
            f"<Sts><Cd>BOOK</Cd></Sts><BookgDt><Dt>{day.isoformat()}</Dt></BookgDt>{when}"
            f"<AcctSvcrRef>{ref}</AcctSvcrRef><BkTxCd/>"
            f"<NtryDtls>{''.join(txs)}</NtryDtls></Ntry>")


def _camt054(*entries) -> bytes:
    return (f"<?xml version=\"1.0\" encoding=\"UTF-8\"?><Document xmlns=\"{NS054}\">"
            f"<BkToCstmrDbtCdtNtfctn><GrpHdr><MsgId>M1</MsgId><CreDtTm>2026-12-19T08:00:00</CreDtTm>"
            f"</GrpHdr><Ntfctn><Id>N1</Id><Acct><Id><IBAN>CH4431999123000889012</IBAN></Id></Acct>"
            f"{''.join(entries)}</Ntfctn></BkToCstmrDbtCdtNtfctn></Document>").encode()


def _camt053(*entries) -> bytes:
    return (f"<?xml version=\"1.0\"?><Document xmlns=\"{NS053}\"><BkToCstmrStmt><GrpHdr><MsgId>S1</MsgId>"
            f"</GrpHdr><Stmt><Id>S1</Id>{''.join(entries)}</Stmt></BkToCstmrStmt></Document>").encode()


# ---------------------------------------------------------------------------
# Lesen (rein)
# ---------------------------------------------------------------------------

def test_credits_are_read_per_txdtls_and_debits_are_ignored():
    """Eine Sammelgutschrift gibt je TxDtls eine Zeile; eine Belastung keine. Gegenprobe: dieselbe
    Buchung als DBIT liest nichts."""
    raw = _camt054(_entry("300.00", [_tx("100.00", "RF18539007547034", acct_ref="TX-A"),
                                     _tx("200.00", None, name="Beat Muster")], ref="E-9"),
                   _entry("50.00", [_tx("50.00", "X")], ind="DBIT", ref="E-10"))
    rows = camt.credits(raw)
    assert [(r.key, r.amount, r.reference, r.debtor) for r in rows] == [
        ("TX-A", D("100.00"), "RF18539007547034", "Muster AG"),
        ("E-9-2", D("200.00"), None, "Beat Muster")]
    assert camt.credits(_camt054(_entry("300.00", [_tx("300.00")], ind="DBIT"))) == []


def test_namespace_and_version_do_not_matter_and_the_key_is_stable():
    """camt.053 und camt.054 (beliebiger Namensraum) lesen gleich; ohne AcctSvcrRef die NtryRef +
    Stelle; zweimal gelesen derselbe Schlüssel. Valuta vor Buchungsdatum, sonst Buchungsdatum."""
    entry = _entry("10.00", [_tx("10.00")], ref="R1", day=date(2026, 12, 1))
    a, b = camt.credits(_camt054(entry)), camt.credits(_camt053(entry))
    assert [r.key for r in a] == [r.key for r in b] == ["R1-1"]
    old = _camt054(entry).replace(b"camt.054.001.08", b"camt.054.001.04")
    assert camt.credits(old) == a
    no_val = camt.credits(_camt054(_entry("10.00", [_tx("10.00")], val=False, day=date(2026, 11, 3))))
    assert no_val[0].day == date(2026, 11, 3)
    plain = _camt054(_entry("10.00", [_tx("10.00")], ref="R1").replace("<AcctSvcrRef>R1</AcctSvcrRef>", ""))
    assert camt.credits(plain)[0].key == "N-R1-1"


def test_unsafe_or_foreign_files_are_refused_with_a_sentence():
    """DOCTYPE/ENTITY, kein XML, kein camt, zu gross – je ein Satz am Feld ``file``."""
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Document>&a;</Document>'
    with pytest.raises(Invalid) as e:
        camt.credits(bomb)
    assert e.value.field == "file" and "DOCTYPE" in e.value.detail
    for raw in (b"kein xml", b"<Document xmlns='urn:iso:std:iso:20022:tech:xsd:pain.001.001.09'>"
                             b"<CstmrCdtTrfInitn/></Document>"):
        with pytest.raises(Invalid) as e:
            camt.credits(raw)
        assert e.value.field == "file" and "camt.054" in e.value.detail
    with pytest.raises(TooLarge):
        camt.credits(b" " * (camt.MAX_BYTES + 1))


# ---------------------------------------------------------------------------
# Zuordnen und buchen
# ---------------------------------------------------------------------------

def test_preview_matches_qrr_and_scor_and_writes_nothing(db, staff, company):
    """QR-Referenz und RF-Referenz finden ihre Rechnung; die Vorschau schreibt nichts. Unbekannte
    Referenz, Fremdwährung, keine Referenz: ohne Zuordnung mit Satz."""
    v1, nr1 = _invoice(db, staff)
    v2, nr2 = _invoice(db, staff, price="100.00")
    raw = _camt054(
        _entry("1037.76", [_tx("1037.76", _qrr(nr1), acct_ref="T1")], ref="E1"),
        _entry("324.30", [_tx("324.30", qrbill.reference(objects.obj_nr(nr2)), kind="SCOR",
                              acct_ref="T2")], ref="E2"),
        _entry("10.00", [_tx("10.00", qrbill.reference("999999999"), acct_ref="T3")], ref="E3"),
        _entry("10.00", [_tx("10.00", _qrr(nr1), ccy="EUR", acct_ref="T4")], ccy="EUR", ref="E4"),
        _entry("5.00", [_tx("5.00", None, acct_ref="T5")], ref="E5"))
    before = db.query(MoneyEvent).count()
    out = bank_file.preview(db, staff, company, raw)
    assert db.query(MoneyEvent).count() == before
    states = [(r["state"], r["reason"]) for r in out["rows"]]
    assert states == [("matched", None), ("matched", None),
                      ("unmatched", "Rechnung 999999999 unbekannt."),
                      ("unmatched", "Fremdwährung EUR."), ("unmatched", "Keine Referenz.")]
    first = out["rows"][0]["invoice"]
    assert first["number"] == objects.obj_nr(nr1) and first["open"] == "1037.76"
    assert first["party"]["object_id"] == v1.party_object_id
    assert out["booked"] == 0 and out["document_object_id"] is None


def test_book_books_matched_rows_once_and_files_the_document(db, staff, company):
    """«Übernehmen» bucht jede zugeordnete Gutschrift (bank, Referenz der Bank, Valuta) und legt die
    Datei als «Bankauszug» an die Gesellschaft; dieselbe Datei noch einmal: alles «schon erfasst»,
    nichts gebucht, dasselbe Dokument. Gegenprobe: eine Rechnung ist danach beglichen."""
    v1, nr1 = _invoice(db, staff)
    day = clock.today() - timedelta(days=2)
    raw = _camt054(_entry("1100.00", [_tx("1037.76", _qrr(nr1), acct_ref="BATCH-1"),
                                      _tx("62.24", None, acct_ref="BATCH-2")], ref="B", day=day))
    out = bank_file.book(db, staff, company, raw, "gutschriften.xml")
    assert out["booked"] == 1
    ev = db.query(MoneyEvent).filter(MoneyEvent.reference == "BATCH-1").one()
    assert (ev.method, ev.doc_date, ev.kind) == ("bank", day, "payment")
    assert payments.balance_of(db, v1).state == "settled"
    doc = db.query(Document).filter(Document.object_id == out["document_object_id"]).one()
    assert doc.art == bank_file.ART and doc.source == "bank"
    assert db.query(DocumentRef).filter(DocumentRef.document_id == doc.id,
                                        DocumentRef.object_id == company).count() == 1
    again = bank_file.book(db, staff, company, raw, "gutschriften.xml")
    assert again["booked"] == 0 and again["document_object_id"] == doc.object_id
    assert [r["state"] for r in again["rows"]] == ["known", "unmatched"]
    assert db.query(MoneyEvent).filter(MoneyEvent.reference == "BATCH-1").count() == 1


def test_a_second_credit_on_a_settled_invoice_is_not_booked(db, staff, company):
    """Zwei Gutschriften auf dieselbe Rechnung in einer Datei: die erste begleicht, die zweite ist
    «schon beglichen». Gegenprobe: eine Teilzahlung lässt die zweite zu."""
    _, nr = _invoice(db, staff)
    full = _camt054(_entry("1037.76", [_tx("1037.76", _qrr(nr), acct_ref="F1")], ref="F1"),
                    _entry("1037.76", [_tx("1037.76", _qrr(nr), acct_ref="F2")], ref="F2"))
    rows = bank_file.preview(db, staff, company, full)["rows"]
    assert rows[1]["state"] == "unmatched" and "schon beglichen" in rows[1]["reason"]
    part = _camt054(_entry("500.00", [_tx("500.00", _qrr(nr), acct_ref="P1")], ref="P1"),
                    _entry("537.76", [_tx("537.76", _qrr(nr), acct_ref="P2")], ref="P2"))
    out = bank_file.book(db, staff, company, part, None)
    assert out["booked"] == 2 and out["rows"][1]["invoice"]["open"] == "537.76"


def test_another_company_and_a_future_value_date_are_not_matched(db, staff, company):
    """Eine Rechnung einer anderen Gesellschaft bzw. eine Valuta in der Zukunft: ohne Zuordnung."""
    other = new_firm(db, "Zweite", "GmbH", own=True)
    _, nr = _invoice(db, staff)
    raw = _camt054(_entry("10.00", [_tx("10.00", _qrr(nr), acct_ref="O1")], ref="O1"))
    row = bank_file.preview(db, staff, other.object_id, raw)["rows"][0]
    assert row["state"] == "unmatched" and "anderen Gesellschaft" in row["reason"]
    future = _camt054(_entry("10.00", [_tx("10.00", _qrr(nr), acct_ref="Z1")], ref="Z1",
                             day=clock.today() + timedelta(days=3)))
    row = bank_file.preview(db, staff, company, future)["rows"][0]
    assert row["state"] == "unmatched" and "Zukunft" in row["reason"]


def test_the_bank_file_needs_buero_and_an_own_company(db, staff, company):
    """Wer ohne «Büro» kommt, wird abgewiesen; eine fremde Firma ebenso."""
    clerk = new_person(db, "employee", first_name="Lea", last_name="Lager", competences=[comp.LAGER])
    raw = _camt054()
    with pytest.raises(Forbidden):
        bank_file.preview(db, clerk, company, raw)
    clerk = new_person(db, "employee", first_name="Urs", last_name="Büro", competences=[comp.BUERO])
    assert bank_file.preview(db, clerk, company, raw)["rows"] == []
    with pytest.raises(Invalid):
        bank_file.preview(db, staff, new_firm(db, "Fremd AG").object_id, raw)


def test_routes_take_the_file_as_multipart(db, staff, company, monkeypatch):
    """Die Routen: Vorschau und Übernehmen über das Formularfeld ``file``; DOCTYPE → 400 mit Feld."""
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: staff
    try:
        _, nr = _invoice(db, staff)
        raw = _camt054(_entry("1037.76", [_tx("1037.76", _qrr(nr), acct_ref="H1")], ref="H1"))
        http = TestClient(app)
        base = f"/api/v1/erp/companies/{company}/bank-file"
        r = http.post(f"{base}/preview", files={"file": ("a.xml", raw, "application/xml")})
        assert r.status_code == 200, r.text
        assert r.json()["rows"][0]["state"] == "matched" and r.json()["booked"] == 0
        r = http.post(base, files={"file": ("a.xml", raw, "application/xml")})
        assert r.status_code == 200, r.text
        assert r.json()["booked"] == 1 and r.json()["document_object_id"]
        bad = b'<?xml version="1.0"?><!DOCTYPE d><Document/>'
        r = http.post(f"{base}/preview", files={"file": ("b.xml", bad, "application/xml")})
        assert r.status_code == 400 and r.json()["field"] == "file"
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
