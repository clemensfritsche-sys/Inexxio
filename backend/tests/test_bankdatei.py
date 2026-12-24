"""►►► **Die Bankdatei (E3)** – camt.054/camt.053 lesen, Gutschriften den Rechnungen zuordnen, buchen
(Soll ``docs/konzept/neubau/e3-geld-herein.md`` «Bankdatei»; ``domain/camt``, ``services/bank_file``). ◄◄◄

Je Regel ein Test und eine Gegenprobe. Die Dateien sind gebaut wie die einer Schweizer Bank
(camt.054.001.08 bzw. camt.053.001.08, Gutschriften mit QR-Referenz und SCOR)."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text
from fastapi.testclient import TestClient

from app.core import clock
from app.core.actor import act
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import camt, pay_reference
from app.domain import competences as comp
from app.domain.errors import Forbidden, Invalid, TooLarge
from app.main import app
from app.models import Document, DocumentRef, MoneyEvent, Voucher
from app.schemas.expenses import BillIn, BillLineIn
from app.schemas.money import ServiceIn
from app.services import bank, bank_file, expenses, fx, invoices, objects, payments, qrbill, reading, sites, tasks
from app.services import money as beleg
from tests.factories import house, new_firm, new_person
from tests import invariants
from tests.runner import session
from tests.test_ausgaben import _paper
from tests.test_geld import line, make_order

D = Decimal
NS054 = "urn:iso:std:iso:20022:tech:xsd:camt.054.001.08"
NS053 = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"


def _credits(raw):
    return camt.both(raw)[0]


def _debits(raw):
    return camt.both(raw)[1]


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


def _own_account(db, staff, firm, raw: bytes) -> bytes:
    """Dieselbe Datei vom Konto einer anderen Gesellschaft – hinterlegt, sonst wiese sie das fremde Konto ab (2a, B8)."""
    bank.add_account(db, staff, firm.object_id, "CH5604835012345678009", "CHF")
    return raw.replace(b"CH9300762011623852957", b"CH5604835012345678009")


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
            f"</GrpHdr><Ntfctn><Id>N1</Id><Acct><Id><IBAN>CH9300762011623852957</IBAN></Id></Acct>"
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
    rows = _credits(raw)
    assert [(camt.shown_key(r.key), r.amount, r.reference, r.debtor) for r in rows] == [
        ("TX-A", D("100.00"), "RF18539007547034", "Muster AG"),
        ("E-9", D("200.00"), None, "Beat Muster")]
    assert _credits(_camt054(_entry("300.00", [_tx("300.00")], ind="DBIT"))) == []


def test_namespace_and_version_do_not_matter_and_the_key_is_stable():
    """camt.053 und camt.054 (beliebiger Namensraum) lesen gleich; ohne AcctSvcrRef eine Prüfsumme; zweimal gelesen derselbe Schlüssel. Valuta vor Buchungsdatum, sonst Buchungsdatum."""
    entry = _entry("10.00", [_tx("10.00")], ref="R1", day=date(2026, 12, 1))
    a, b = _credits(_camt054(entry)), _credits(_camt053(entry))
    assert [r.key for r in a] == [r.key for r in b] and camt.shown_key(a[0].key) == "R1"
    old = _camt054(entry).replace(b"camt.054.001.08", b"camt.054.001.04")
    assert _credits(old) == a
    no_val = _credits(_camt054(_entry("10.00", [_tx("10.00")], val=False, day=date(2026, 11, 3))))
    assert no_val[0].day == date(2026, 11, 3)
    plain = _camt054(_entry("10.00", [_tx("10.00")], ref="R1").replace("<AcctSvcrRef>R1</AcctSvcrRef>", ""))
    # Ohne sie eine Prüfsumme – nie ``NtryRef`` allein: dort steht bei Sammelgutschriften die QR-IBAN, jeden Tag dieselbe.
    assert _credits(plain)[0].key.startswith(camt.MARK)
    other = _camt054(_entry("10.00", [_tx("10.00")], ref="R1", day=date(2026, 12, 2))
                     .replace("<AcctSvcrRef>R1</AcctSvcrRef>", ""))
    assert _credits(other)[0].key != _credits(plain)[0].key


def test_unsafe_or_foreign_files_are_refused_with_a_sentence():
    """DOCTYPE/ENTITY, kein XML, kein camt, zu gross – je ein Satz am Feld ``file``."""
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Document>&a;</Document>'
    with pytest.raises(Invalid) as e:
        _credits(bomb)
    assert e.value.field == "file" and "DOCTYPE" in e.value.detail
    for raw in (b"kein xml", b"<Document xmlns='urn:iso:std:iso:20022:tech:xsd:pain.001.001.09'>"
                             b"<CstmrCdtTrfInitn/></Document>"):
        with pytest.raises(Invalid) as e:
            _credits(raw)
        assert e.value.field == "file" and "camt.054" in e.value.detail
    with pytest.raises(TooLarge):
        _credits(b" " * (camt.MAX_BYTES + 1))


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
    ev = db.query(MoneyEvent).filter(MoneyEvent.reference.startswith("BATCH-1" + camt.MARK)).one()
    assert (ev.method, ev.doc_date, ev.kind) == ("bank", day, "payment")
    assert payments.balance_of(db, v1).state == "settled"
    doc = db.query(Document).filter(Document.object_id == out["document_object_id"]).one()
    assert doc.art == bank_file.ART and doc.source == "bank"
    assert db.query(DocumentRef).filter(DocumentRef.document_id == doc.id,
                                        DocumentRef.object_id == company).count() == 1
    again = bank_file.book(db, staff, company, raw, "gutschriften.xml")
    assert again["booked"] == 0 and again["document_object_id"] == doc.object_id
    assert [r["state"] for r in again["rows"]] == ["known", "unmatched"]
    assert db.query(MoneyEvent).filter(MoneyEvent.reference.startswith("BATCH-1" + camt.MARK)).count() == 1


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
    row = bank_file.preview(db, staff, other.object_id, _own_account(db, staff, other, raw))["rows"][0]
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


# ---------------------------------------------------------------------------
# E6-3 – Belastungen aus der Bankdatei (Bau-Soll ``e5b-e6-ausland-ausgaben.md`` L16, §6 «E6-3»)
# ---------------------------------------------------------------------------

QRR_A = "210000000003139471430009017"
RF_B = "RF18539007547034"


def _dbit(amount, ref=None, *, ccy="CHF", acct_ref=None, name="Verzinkerei Rheintal AG", instructed=None):
    refs = f"<Refs><AcctSvcrRef>{acct_ref}</AcctSvcrRef></Refs>" if acct_ref else ""
    rmt = (f"<RmtInf><Strd><CdtrRefInf><Ref>{ref}</Ref></CdtrRefInf></Strd></RmtInf>") if ref else ""
    instd = (f"<AmtDtls><InstdAmt><Amt Ccy=\"{instructed[1]}\">{instructed[0]}</Amt></InstdAmt></AmtDtls>"
             if instructed else "")
    return (f"<TxDtls>{refs}<Amt Ccy=\"{ccy}\">{amount}</Amt><CdtDbtInd>DBIT</CdtDbtInd>{instd}"
            f"<RltdPties><Cdtr><Pty><Nm>{name}</Nm></Pty></Cdtr></RltdPties>{rmt}</TxDtls>")


def _supplier_bill(db, staff, name, *, price="395.00", ref=None, number="R-1", currency="CHF", tax_code="normal"):
    """Eine Lieferantenrechnung am Auftrag (Kosten, gedruckte MWST gerechnet) – das Geldereignis."""
    order = make_order(db, staff)
    firm = new_firm(db, name, country="Deutschland" if currency != "CHF" else "Schweiz")
    doc = _paper(db, order.object_id, name=f"{name} {number}")
    data = BillIn(document=doc.object_id, party=firm.object_id, number=number, day=clock.today(),
                  currency=currency, pay_reference=ref,
                  lines=[BillLineIn(kind="goods" if currency != "CHF" else "cost", text="Verzinken", price=price,
                                    tax_code=tax_code)])
    return expenses.book(db, staff, order.object_id, data, at_order=True)


def test_the_key_belongs_to_the_booking_not_to_the_file():
    """Dieselbe Referenz an mehreren Zahlungen: jede hat ihren Schlüssel, und er bleibt – in anderer Reihenfolge, allein in einer
    anderen Datei, mit anderem davor. Zwei ganz gleiche zählen; Gutschrift und Belastung sind nie dieselbe."""
    day, next_ = date(2026, 11, 3), date(2026, 11, 4)
    a, b = _tx("100.00", QRR_A, acct_ref="S"), _tx("200.00", QRR_A, acct_ref="S")
    one, two = _entry("300.00", [a, b], day=day), _entry("300.00", [b, a], day=day)
    other, fee = _entry("50.00", [_tx("50.00", acct_ref="S")], ref="E-2", day=day), _entry("7.00", [], ref="E-3", day=day)
    out = _entry("50.00", [_dbit("50.00", acct_ref="S")], ind="DBIT", ref="E-4", day=day)
    later = _entry("50.00", [_tx("50.00", acct_ref="S")], ref="E-2", day=next_)

    def keys(*entries, make=_camt054):
        credits, debits = camt.both(make(*entries))
        return {(r.amount, r.day, type(r).__name__): r.key for r in (*credits, *debits)}
    whole = keys(one, other, fee, out, later)
    assert len(set(whole.values())) == 6
    assert keys(later, out, fee, other, two, make=_camt053) == whole
    for alone in (one, other, fee, out, later):
        assert keys(alone).items() <= whole.items()
    twin = [r.key for r in _credits(_camt054(other, other))]
    assert len(set(twin)) == 2 and twin[0] == whole[D("50.00"), day, "Credit"]


def test_equal_payments_keep_their_key_in_another_order():
    """Gleiche Referenz, Tag und Betrag, aber zwei Rechnungen: gezählt wird nach der Zahlungsreferenz, nicht nach der Stelle."""
    a, b = _tx("100.00", QRR_A, acct_ref="S"), _tx("100.00", RF_B, acct_ref="S")
    ways = [{r.reference: r.key for r in _credits(_camt054(_entry("200.00", txs)))} for txs in ([a, b], [b, a])]
    assert ways[0] == ways[1] and len(set(ways[0].values())) == 2


def test_debits_are_read_from_dbit_only():
    """Belastungen (DBIT) mit Empfänger (Cdtr), Referenz, InstdAmt; Gutschriften gehören nicht dazu.
    Gegenprobe: dieselbe Buchung als CRDT gibt keine Belastung."""
    raw = _camt054(_entry("427.00", [_dbit("427.00", QRR_A, acct_ref="D-1")], ind="DBIT", ref="E-1"),
                   _entry("50.00", [_tx("50.00", "X", acct_ref="C-1")], ref="E-2"),
                   _entry("940.00", [_dbit("940.00", RF_B, instructed=("1000.00", "EUR"))], ind="DBIT", ref="E-3"))
    rows = _debits(raw)
    assert [(camt.shown_key(r.key), r.amount, r.reference, r.creditor, r.instructed) for r in rows] == [
        ("D-1", D("427.00"), QRR_A, "Verzinkerei Rheintal AG", None),
        ("E-3", D("940.00"), RF_B, "Verzinkerei Rheintal AG", (D("1000.00"), "EUR"))]
    assert [camt.shown_key(r.key) for r in _credits(raw)] == ["C-1"]
    assert _debits(_camt054(_entry("10.00", [_tx("10.00")]))) == []


def test_pay_reference_is_checked_by_the_code():
    """QRR (Modulo 10 rekursiv) und RF (modulo 97) – Leerzeichen gleich, kompakt gespeichert; falsche Prüfziffer,
    falsche Länge, eine Mitteilung: ein Satz am Feld ``pay_reference``."""
    assert pay_reference.of("21 00000 00003 13947 14300 09017") == QRR_A
    assert pay_reference.of("rf18 5390 0754 7034") == RF_B
    assert pay_reference.grouped(QRR_A) == "21 00000 00003 13947 14300 09017"
    assert pay_reference.of("") is None
    for bad in ("210000000003139471430009018", "2100000000031394714300090", "RF19539007547034", "Rechnung 4711"):
        with pytest.raises(Invalid) as err:
            pay_reference.of(bad)
        assert err.value.field == "pay_reference", bad
    # Der Leser des Gelesenen (die KI liest ab, der Code prüft): eine falsche Prüfziffer wird nicht vorbelegt.
    assert reading.bill_read({"Zahlungsreferenz": "210000000003139471430009017"})["pay_reference"] == \
        "21 00000 00003 13947 14300 09017"
    assert "pay_reference" not in reading.bill_read({"Zahlungsreferenz": "210000000003139471430009018"})


def test_bill_keeps_its_pay_reference(db, staff):
    """Gebucht kompakt am Geldereignis, gezeigt in Gruppen; eine falsche wird am Feld abgewiesen; dieselbe Referenz
    an einer zweiten Rechnung ist ein Hinweis (die Bankdatei ordnet dann keine zu)."""
    event = _supplier_bill(db, staff, "Verzinkerei Rheintal", ref="21 00000 00003 13947 14300 09017")
    assert event.pay_reference == QRR_A
    bill = expenses.bills_of(db, db.get(Voucher, event.voucher_id))[0]
    assert bill["pay_reference"] == "21 00000 00003 13947 14300 09017"
    order = make_order(db, staff)
    firm = new_firm(db, "Laser AG")
    doc = _paper(db, order.object_id, name="Laser")
    data = BillIn(document=doc.object_id, party=firm.object_id, number="L-1", day=clock.today(),
                  pay_reference="210000000003139471430009018",
                  lines=[BillLineIn(kind="cost", text="Laser", price="100.00", tax_code="normal")])
    with pytest.raises(Invalid) as err:
        expenses.preview(db, staff, order.object_id, data, at_order=True)
    assert err.value.field == "pay_reference"
    out = expenses.preview(db, staff, order.object_id, data.model_copy(update={"pay_reference": QRR_A}),
                           at_order=True)
    assert any("trägt schon eine andere Lieferantenrechnung" in h for h in out["hints"])


def test_debit_matched_only_by_reference(db, staff, company):
    """►► **Wächter L16**: zwei Lieferantenrechnungen über denselben Betrag (427.00) bei zwei Lieferanten – die
    Belastung mit der Referenz der zweiten trifft die zweite; ohne Referenz bzw. mit unbekannter Referenz bleibt
    sie «ohne Zuordnung», obwohl der Betrag passt. Gegenprobe (im Rundenbericht): zugeordnet über den Betrag → die
    erste Rechnung wird getroffen → rot. ◄◄"""
    a = _supplier_bill(db, staff, "Verzinkerei Rheintal", ref=QRR_A)
    b = _supplier_bill(db, staff, "Laser AG", ref=RF_B)
    raw = _camt054(_entry("427.00", [_dbit("427.00", "RF18 5390 0754 7034", acct_ref="B1", name="Laser AG")],
                          ind="DBIT", ref="B1"),
                   _entry("427.00", [_dbit("427.00", None, acct_ref="B2")], ind="DBIT", ref="B2"),
                   _entry("427.00", [_dbit("427.00", qrbill.reference("4711"), acct_ref="B3")], ind="DBIT", ref="B3"))
    before = db.query(MoneyEvent).count()
    out = bank_file.preview(db, staff, company, raw)
    assert db.query(MoneyEvent).count() == before and out["rows"] == []
    hit, none, unknown = out["debits"]
    assert hit["state"] == "matched" and hit["bill"]["party"]["object_id"] == b.party_object_id
    assert hit["bill"]["number"] == "R-1" and hit["bill"]["open"] == "427.00"
    assert hit["bill"]["party"]["object_id"] != a.party_object_id
    assert none["state"] == "unmatched" and none["reason"].startswith("Keine Referenz") and none["bill"] is None
    assert unknown["state"] == "unmatched" and "Keine Lieferantenrechnung" in unknown["reason"]


def test_debit_books_through_payments_record_once(db, staff, company):
    """Abnahme E6-3 (1): gebucht über ``payments.record`` am Ausgabe-Beleg (Weg ``bank``, Referenz der Bank) – die
    Lieferantenrechnung ist bezahlt, die Aufgabe «bezahlen» weg; dieselbe Datei noch einmal: «schon erfasst».
    Abnahme (2): eine Belastung ohne Referenz bleibt ohne Zuordnung – von Hand bezahlen geht."""
    a = _supplier_bill(db, staff, "Verzinkerei Rheintal", ref=QRR_A)
    other = _supplier_bill(db, staff, "Laser AG", price="100.00", number="L-1")
    va, vo_ = db.get(Voucher, a.voucher_id), db.get(Voucher, other.voucher_id)
    raw = _camt054(_entry("427.00", [_dbit("427.00", QRR_A, acct_ref="P1")], ind="DBIT", ref="P1"),
                   _entry("108.10", [_dbit("108.10", None, acct_ref="P2")], ind="DBIT", ref="P2"))
    out = bank_file.book(db, staff, company, raw, "belastungen.xml")
    assert out["booked"] == 1
    paid = db.query(MoneyEvent).filter(MoneyEvent.reference.startswith("P1" + camt.MARK)).one()
    assert (paid.kind, paid.method, paid.voucher_id) == ("payment", "bank", va.id)
    assert payments.balance_of(db, va).open == 0
    assert not any(t.key == f"money-pay:{a.id}" for t in tasks.collect(db))
    doc = db.query(Document).filter(Document.object_id == out["document_object_id"]).one()
    assert doc.facts["Belastungen"] == "2"
    again = bank_file.book(db, staff, company, raw, "belastungen.xml")
    assert again["booked"] == 0 and [r["state"] for r in again["debits"]] == ["known", "unmatched"]
    payments.record(db, staff, vo_, day=clock.today(), amount=D("108.10"), method="bank", reference="P2")
    assert payments.balance_of(db, vo_).open == 0


def test_debit_on_a_paid_bill_or_a_shared_reference_is_not_booked(db, staff, company):
    """Schon bezahlt (von Hand) → «schon bezahlt»; zweimal in derselben Datei → die zweite «schon bezahlt»;
    dieselbe Referenz an zwei Rechnungen → «2 Lieferantenrechnungen …» (von Hand)."""
    a = _supplier_bill(db, staff, "Verzinkerei Rheintal", ref=QRR_A)
    twice = _camt054(_entry("427.00", [_dbit("427.00", QRR_A, acct_ref="T1")], ind="DBIT", ref="T1"),
                     _entry("427.00", [_dbit("427.00", QRR_A, acct_ref="T2")], ind="DBIT", ref="T2"))
    rows = bank_file.preview(db, staff, company, twice)["debits"]
    assert rows[0]["state"] == "matched" and "schon bezahlt" in rows[1]["reason"]
    payments.record(db, staff, db.get(Voucher, a.voucher_id), day=clock.today(), amount=D("427.00"), method="bank")
    rows = bank_file.preview(db, staff, company, twice)["debits"]
    assert [r["state"] for r in rows] == ["unmatched", "unmatched"] and "schon bezahlt" in rows[0]["reason"]
    _supplier_bill(db, staff, "Laser AG", ref=RF_B)
    _supplier_bill(db, staff, "Stanzerei AG", ref=RF_B, number="S-1")
    shared = _camt054(_entry("427.00", [_dbit("427.00", RF_B, acct_ref="S1")], ind="DBIT", ref="S1"))
    row = bank_file.preview(db, staff, company, shared)["debits"][0]
    assert row["state"] == "unmatched" and row["reason"].startswith("2 Lieferantenrechnungen")


def test_debit_in_foreign_currency_needs_the_instructed_amount(db, staff, company):
    """Lieferantenrechnung 1'000 EUR: belastet CHF 938.50 mit InstdAmt 1'000 EUR → gebucht, Kurs «Bank»; ohne
    InstdAmt → ohne Zuordnung mit Satz; eine andere Gesellschaft findet sie nicht."""
    fx.enter(db, staff, currency="EUR", month=clock.today().replace(day=1), rate="0.94")
    bill = _supplier_bill(db, staff, "Stahl GmbH", price="1000.00", ref=RF_B, currency="EUR", tax_code="none")
    bare = _camt054(_entry("938.50", [_dbit("938.50", RF_B, acct_ref="F0")], ind="DBIT", ref="F0"))
    row = bank_file.preview(db, staff, company, bare)["debits"][0]
    assert row["state"] == "unmatched" and "InstdAmt" in row["reason"]
    other = new_firm(db, "Zweite", "GmbH", own=True)
    row = bank_file.preview(db, staff, other.object_id, _own_account(db, staff, other, bare))["debits"][0]
    assert row["state"] == "unmatched" and "Keine Lieferantenrechnung" in row["reason"]
    raw = _camt054(_entry("938.50", [_dbit("938.50", RF_B, acct_ref="F1", instructed=("1000.00", "EUR"))],
                          ind="DBIT", ref="F1"))
    out = bank_file.book(db, staff, company, raw, None)
    assert out["booked"] == 1 and out["debits"][0]["bill"]["currency"] == "EUR"
    paid = db.query(MoneyEvent).filter(MoneyEvent.reference.startswith("F1" + camt.MARK)).one()
    assert (paid.rate, paid.rate_source) == (D("0.938500"), "Bank")
    assert payments.balance_of(db, db.get(Voucher, bill.voucher_id)).open == 0


def test_i38_pay_reference_is_valid_and_compact(db, staff):
    """I38 über den Bestand; Gegenprobe: eine Referenz mit Leerzeichen bzw. falscher Prüfziffer an der Zeile
    (am Dienst vorbei) → rot – die Belastung fände sie nie."""
    event = _supplier_bill(db, staff, "Verzinkerei Rheintal", ref=QRR_A)
    assert {f.check.key: f for f in invariants.run(db, only={"I38"})}["I38"].ok
    db.execute(text("SET LOCAL session_replication_role = replica"))      # Geldereignisse sind append-only
    db.execute(text("UPDATE money_events SET pay_reference = :r WHERE id = :e"),
               {"r": "210000000003139471430009018", "e": event.id})
    db.execute(text("SET LOCAL session_replication_role = DEFAULT"))
    assert not {f.check.key: f for f in invariants.run(db, only={"I38"})}["I38"].ok


QRR_C = "000000000000000000000012347"   # QR-Referenz einer zweiten Rechnung desselben Lieferanten (Prüfziffer 7)


def test_debit_pays_the_bill_of_its_reference_not_the_oldest(db, staff, company):
    """►► **Befund der Prüfung (E6-3)**: zwei Lieferantenrechnungen desselben Lieferanten am selben Ort (A älter,
    B jünger). Im E-Banking wird zuerst B bezahlt, dann A. Die Belastung mit der Referenz von B bezahlt **B** (nicht
    der Reihe nach A); A bleibt offen und mit der Aufgabe «bezahlen»; die spätere Belastung von A wird zugeordnet und
    gebucht (vorher: «schon bezahlt» – die echte Zahlung von A blieb liegen). ◄◄"""
    assert pay_reference.problem(QRR_C) is None
    order = make_order(db, staff)
    firm = new_firm(db, "Verzinkerei Rheintal")
    def bill(number, ref):
        doc = _paper(db, order.object_id, name=f"Verzinkerei {number}")
        data = BillIn(document=doc.object_id, party=firm.object_id, number=number, day=clock.today(),
                      due_on=clock.today(), pay_reference=ref,
                      lines=[BillLineIn(kind="cost", text="Verzinken", price="395.00", tax_code="normal")])
        return expenses.book(db, staff, order.object_id, data, at_order=True)
    a, b = bill("A-1", QRR_C), bill("B-1", QRR_A)
    voucher = db.get(Voucher, a.voucher_id)
    first = _camt054(_entry("427.00", [_dbit("427.00", QRR_A, acct_ref="PB")], ind="DBIT", ref="PB"))
    assert bank_file.book(db, staff, company, first, None)["booked"] == 1
    opens = {r["number"]: r["open"] for r in expenses.bills_of(db, voucher)}
    assert opens == {"A-1": "427.00", "B-1": "0.00"}
    keys = {t.key for t in tasks.collect(db)}
    assert f"money-pay:{a.id}" in keys and f"money-pay:{b.id}" not in keys
    second = _camt054(_entry("427.00", [_dbit("427.00", QRR_C, acct_ref="PA")], ind="DBIT", ref="PA"))
    row = bank_file.preview(db, staff, company, second)["debits"][0]
    assert row["state"] == "matched" and row["bill"]["number"] == "A-1", row["reason"]
    assert bank_file.book(db, staff, company, second, None)["booked"] == 1
    assert {r["number"]: r["open"] for r in expenses.bills_of(db, voucher)} == {"A-1": "0.00", "B-1": "0.00"}
    # Die Zahlung von B gegengebucht: B ist wieder offen, A bleibt bezahlt (die Zahlung an A zielt auf A).
    paid_b = db.query(MoneyEvent).filter(MoneyEvent.reference.startswith("PB" + camt.MARK)).one()
    assert paid_b.pays_id == b.id
    payments.reverse(db, staff, paid_b.id, reason="Falsch eingelesen")
    assert {r["number"]: r["open"] for r in expenses.bills_of(db, voucher)} == {"A-1": "0.00", "B-1": "427.00"}
    assert {f.check.key: f for f in invariants.run(db, only={"I38"})}["I38"].ok
    # Gegenprobe I38: die Zahlung zeigt (am Dienst vorbei) auf eine Lieferantenrechnung eines anderen Belegs → rot.
    foreign = _supplier_bill(db, staff, "Laser AG", ref=RF_B)
    db.execute(text("SET LOCAL session_replication_role = replica"))
    db.execute(text("UPDATE money_events SET pays_id = :f WHERE id = :p"), {"f": foreign.id, "p": paid_b.id})
    db.execute(text("SET LOCAL session_replication_role = DEFAULT"))
    assert not {f.check.key: f for f in invariants.run(db, only={"I38"})}["I38"].ok


def test_pay_reference_outside_ascii_is_a_sentence_not_a_crash():
    """Befund der Prüfung: «²» und «ä» gelten in Python als Ziffer bzw. Buchstabe – vorher ValueError (500) statt
    eines Satzes am Feld."""
    for bad in ("²" * 27, "RF18ä", "١٢" * 13 + "١"):
        with pytest.raises(Invalid) as err:
            pay_reference.of(bad)
        assert err.value.field == "pay_reference", bad


def test_a_payment_entered_by_hand_makes_the_file_ask_instead_of_booking_twice(db, staff, company):
    """►► Eine Teilzahlung von Hand (ohne Referenz der Bank), dann dieselbe in der Datei: «vielleicht schon erfasst»,
    nicht gebucht – ausser ein Mensch wählt sie. ◄◄ Bug-Form: sie stand doppelt im Journal. Gegenproben: anderer
    Betrag, zehn Tage daneben, gegengebucht – jede ist gewöhnlich zugeordnet."""
    voucher, nr = _invoice(db, staff)
    today = clock.today()
    hand = payments.record(db, staff, voucher, day=today - timedelta(days=3), amount=Decimal("400.00"), method="bank")
    file = lambda amount, key, day=today: _camt054(  # noqa: E731
        _entry(amount, [_tx(amount, _qrr(nr), acct_ref=key)], ref=key, day=day))
    [row] = bank_file.preview(db, staff, company, file("400.00", "K1"))["rows"]
    assert row["state"] == "maybe" and "von Hand" in row["reason"] and row["invoice"]
    assert bank_file.book(db, staff, company, file("400.00", "K1"), None)["booked"] == 0
    assert bank_file.preview(db, staff, company, file("401.00", "K2"))["rows"][0]["state"] == "matched"
    far = file("400.00", "K3", today - timedelta(days=11))
    assert bank_file.preview(db, staff, company, far)["rows"][0]["state"] == "matched"
    # Zwei gleiche Gutschriften, eine Zahlung von Hand: nur eine ist fraglich.
    two = _camt054(_entry("800.00", [_tx("400.00", _qrr(nr), acct_ref="Z1"), _tx("400.00", _qrr(nr), acct_ref="Z2")]))
    assert [r["state"] for r in bank_file.preview(db, staff, company, two)["rows"]] == ["maybe", "matched"]
    asked = bank_file.preview(db, staff, company, file("400.00", "K1"))["rows"][0]["key"]
    assert bank_file.book(db, staff, company, file("400.00", "K1"), None, also=[asked])["booked"] == 1
    assert payments.balance_of(db, voucher).open == Decimal("237.76")
    payments.reverse(db, staff, hand.id, reason="Doppelt")
    assert bank_file.preview(db, staff, company, file("400.00", "K4", today - timedelta(days=1)))["rows"][0]["state"] == "matched"


def test_a_payment_by_hand_pays_the_chosen_bill(db, staff, company, monkeypatch):
    """►► «Für welche Rechnung?» – von Hand gilt dasselbe wie aus der Datei. ◄◄ Bug-Form: bezahlt war immer die
    älteste. Gegenproben: ohne Wahl die älteste; eine bezahlte oder fremde Rechnung weist am Feld ``pays`` ab."""
    a = _supplier_bill(db, staff, "Verzinkerei Rheintal", number="A-1")
    voucher = db.get(Voucher, a.voucher_id)
    doc = _paper(db, payments.place_of(db, voucher), name="B-1")
    b = expenses.book(db, staff, payments.place_of(db, voucher), BillIn(
        document=doc.object_id, party=voucher.party_object_id, number="B-1", day=clock.today(),
        lines=[BillLineIn(kind="cost", text="Verzinken", price="395.00", tax_code="normal")]), at_order=True)
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: staff
    url = f"/api/v1/erp/money/vouchers/{voucher.id}/payments"
    http = TestClient(app)
    try:
        res = http.post(url, json={"amount": "427.00", "method": "bank", "pays": b.id})
        assert res.status_code == 200, res.text
        assert {r["number"]: r["open"] for r in expenses.bills_of(db, voucher)} == {"A-1": "427.00", "B-1": "0.00"}
        foreign = _supplier_bill(db, staff, "Laser AG")
        for wrong in (b.id, foreign.id):
            res = http.post(url, json={"amount": "10.00", "method": "bank", "pays": wrong})
            assert res.status_code == 400 and res.json()["field"] == "pays", res.text
        # Ohne Wahl gleicht es der Zahlung von eben: gefragt wird, ob es eine zweite ist.
        res = http.post(url, json={"amount": "427.00", "method": "bank"})
        assert res.status_code == 409 and (res.json()["code"], res.json()["field"]) == ("ask", "sure")
        assert http.post(url, json={"amount": "427.00", "method": "bank", "sure": True}).status_code == 200
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
    assert all(r["open"] == "0.00" for r in expenses.bills_of(db, voucher))


def test_more_than_open_is_never_booked_to_one_invoice(db, staff, company):
    """Bug-Form (Analyse «Geld im Auftrag», U50): eine Zahlung für zwei Rechnungen landete ganz an der einen, die andere
    blieb offen und wurde gemahnt. Gegenprobe: genau der Betrag geht durch."""
    _, nr = _invoice(db, staff)
    more = _camt054(_entry("2000.00", [_tx("2000.00", _qrr(nr), acct_ref="M1")], ref="M1"))
    row, = bank_file.preview(db, staff, company, more)["rows"]
    assert row["state"] == "unmatched" and "mehrere Rechnungen" in row["reason"]
    assert bank_file.book(db, staff, company, more, None)["booked"] == 0
    event = _supplier_bill(db, staff, "Verzinkerei Rheintal", ref=QRR_A)
    out = _camt054(_entry("900.00", [_dbit("900.00", QRR_A, acct_ref="M2")], ind="DBIT", ref="M2"))
    row, = bank_file.preview(db, staff, company, out)["debits"]
    assert row["state"] == "unmatched" and "Lieferantenrechnung R-1" in row["reason"]
    assert payments.balance_of(db, db.get(Voucher, event.voucher_id)).open == D("427.00")
    exact = _camt054(_entry("1037.76", [_tx("1037.76", _qrr(nr), acct_ref="M3")], ref="M3"))
    assert bank_file.book(db, staff, company, exact, None)["booked"] == 1


@pytest.mark.parametrize("amount", ["NaN", "Infinity", "-Infinity", "abc", ""])
def test_an_amount_that_is_no_number_is_said(amount):
    for ind in ("CRDT", "DBIT"):
        with pytest.raises(Invalid, match="keinen lesbaren Betrag") as e:
            camt.both(_camt054(_entry(amount, [_tx(amount)], ind=ind)))
        assert e.value.field == "file"
