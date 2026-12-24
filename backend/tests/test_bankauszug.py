"""►►► **Der Kontoauszug vollständig** (Buchhaltung 2a, Soll ``docs/konzept/buchhaltung-start.md`` B1–B10). ◄◄◄

Die Dateien baut dieser Test selbst – mit Ständen, geprüft gegen das amtliche Schema (``tests/iso20022``). Das Beispiel mit zwei
Seiten steht wörtlich im Handbuch der SIX (Version 2.3, Ziff. 3.11)."""

from __future__ import annotations

import re
import subprocess
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.actor import act
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import bank as rules
from app.domain import camt
from app.domain import competences as comp
from app.domain import money
from app.domain.errors import Conflict, Forbidden, Invalid
from app.main import app
from app.models import BankAccount, BankLine, BankStatement, Document, MoneyEvent
from app.services import bank, bank_explain, bank_file, documents, history, payments, sites
from tests import invariants
from tests.factories import house, new_person
from tests.runner import REQUIRE_DB, session
from tests.test_bankdatei import _invoice, _qrr

D = Decimal
IBAN = "CH9300762011623852957"          # die der Testgesellschaft (``factories.house``)
OTHER = "CH5604835012345678009"
QR = "CH4431999123000889012"
XSD = Path(__file__).parent / "iso20022" / "camt.053.001.08.xsd"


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
    who = new_person(db, "admin")
    act(db, "person", who.object_id, "test")
    return who


@pytest.fixture
def firm(db):
    return sites.find_operator(db)


# ---------------------------------------------------------------------------
# Der Erzeuger: aus einer Liste von Zeilen eine Datei mit Ständen
# ---------------------------------------------------------------------------

def tx(amount, *, ref=None, own=None, name=None, ind="CRDT", ccy="CHF"):
    refs = f"<Refs><AcctSvcrRef>{own}</AcctSvcrRef></Refs>" if own else ""
    role = "Dbtr" if ind == "CRDT" else "Cdtr"
    party = f"<RltdPties><{role}><Pty><Nm>{name}</Nm></Pty></{role}></RltdPties>" if name else ""
    rmt = (f"<RmtInf><Strd><CdtrRefInf><Tp><CdOrPrtry><Prtry>QRR</Prtry></CdOrPrtry></Tp><Ref>{ref}</Ref></CdtrRefInf>"
           f"</Strd></RmtInf>") if ref else ""
    return f'<TxDtls>{refs}<Amt Ccy="{ccy}">{amount}</Amt><CdtDbtInd>{ind}</CdtDbtInd>{party}{rmt}</TxDtls>'


def ntry(amount, day, *, own="", txs=(), back=False, status="BOOK", ccy="CHF", info=None):
    """Eine Buchung – ``amount`` mit Vorzeichen."""
    n = D(amount)
    ref = f"<AcctSvcrRef>{own}</AcctSvcrRef>" if own else ""
    return (f'<Ntry><NtryRef>{QR}</NtryRef><Amt Ccy="{ccy}">{abs(n)}</Amt><CdtDbtInd>{"DBIT" if n < 0 else "CRDT"}</CdtDbtInd>'
            f'{"<RvslInd>true</RvslInd>" if back else ""}<Sts><Cd>{status}</Cd></Sts><BookgDt><Dt>{day}</Dt></BookgDt>'
            f'<ValDt><Dt>{day}</Dt></ValDt>{ref}<BkTxCd><Prtry><Cd>X</Cd></Prtry></BkTxCd>'
            f'{"<NtryDtls>" + "".join(txs) + "</NtryDtls>" if txs else ""}'
            f'{f"<AddtlNtryInf>{info}</AddtlNtryInf>" if info else ""}</Ntry>')


def bal(code, amount, day, *, part=False, ccy="CHF"):
    n = D(amount)
    sub = "<SubTp><Cd>INTM</Cd></SubTp>" if part else ""
    return (f'<Bal><Tp><CdOrPrtry><Cd>{code}</Cd></CdOrPrtry>{sub}</Tp><Amt Ccy="{ccy}">{abs(n)}</Amt>'
            f'<CdtDbtInd>{"DBIT" if n < 0 else "CRDT"}</CdtDbtInd><Dt><Dt>{day}</Dt></Dt></Bal>')


def auszug(start, end, opening, closing, *entries, iban=IBAN, ccy="CHF", ident=None, nr=1, page=1, last=True) -> bytes:
    first, final = page > 1, not last
    return (f'<?xml version="1.0" encoding="UTF-8"?><Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.053.001.08">'
            f'<BkToCstmrStmt><GrpHdr><MsgId>M-{start}-{page}</MsgId><CreDtTm>{end}T20:00:00</CreDtTm><MsgPgntn><PgNb>{page}</PgNb>'
            f'<LastPgInd>{"true" if last else "false"}</LastPgInd></MsgPgntn></GrpHdr><Stmt><Id>{ident or f"S-{start}-{end}-{page}"}</Id>'
            f'<ElctrncSeqNb>{nr}</ElctrncSeqNb><CreDtTm>{end}T20:00:00</CreDtTm><FrToDt><FrDtTm>{start}T00:00:00</FrDtTm>'
            f'<ToDtTm>{end}T23:59:59</ToDtTm></FrToDt><Acct><Id><IBAN>{iban}</IBAN></Id><Ccy>{ccy}</Ccy></Acct>'
            f'{bal("OPBD", opening, start, part=first, ccy=ccy)}{bal("CLBD", closing, end, part=final, ccy=ccy)}{"".join(entries)}'
            f'</Stmt></BkToCstmrStmt></Document>').encode()


JAN = auszug("2027-01-01", "2027-01-31", "0", "19985.00",
             ntry("20000.00", "2027-01-05", own="A1", info="Stammkapital"),
             ntry("-15.00", "2027-01-31", own="A2", info="Kontogebühr"))


def read(db, staff, firm, raw, name="auszug.xml"):
    return bank_file.book(db, staff, firm.object_id, raw, name)


def account(db, staff, firm, currency="CHF"):
    return next(a for a in bank.view(db, staff, firm.object_id)["accounts"] if a["currency"] == currency)


def amounts(db):
    return [x.amount for x in db.query(BankLine).order_by(BankLine.id)]


# ---------------------------------------------------------------------------
# Der Erzeuger stimmt
# ---------------------------------------------------------------------------

def test_the_files_of_this_test_follow_the_official_schema(tmp_path):
    """Sonst prüften wir unsere Fehler mit unseren Fehlern. Gegenprobe: ohne Schlussstand-Betrag ungültig."""
    good = tmp_path / "gut.xml"
    good.write_bytes(auszug("2027-01-01", "2027-01-31", "0", "85", ntry("100.00", "2027-01-05", own="A", txs=[tx("100.00", own="T")]),
                            ntry("-15.00", "2027-01-31", own="B", back=True, info="x")))
    bad = tmp_path / "schlecht.xml"
    bad.write_bytes(good.read_bytes().replace(b"<CdtDbtInd>CRDT</CdtDbtInd><Dt>", b"<Dt>"))
    run = lambda f: subprocess.run(["xmllint", "--noout", "--schema", str(XSD), str(f)], capture_output=True)  # noqa: E731
    try:
        ok, wrong = run(good), run(bad)
    except FileNotFoundError:
        assert not REQUIRE_DB, "xmllint fehlt (Paket libxml2-utils) – in der CI ist die Prüfung Pflicht"
        pytest.skip("xmllint fehlt")
    assert ok.returncode == 0, ok.stderr.decode()
    assert wrong.returncode != 0


# ---------------------------------------------------------------------------
# B1–B10
# ---------------------------------------------------------------------------

def test_b1_a_statement_that_does_not_add_up_is_refused(db, staff, firm):
    raw = JAN.replace(b"19985.00", b"19985.10")
    for call in (lambda: bank_file.preview(db, staff, firm.object_id, raw), lambda: read(db, staff, firm, raw)):
        with pytest.raises(Invalid) as e:
            call()
        assert e.value.field == "file" and "Differenz CHF 0.10" in e.value.detail
    assert db.query(BankStatement).count() == db.query(Document).filter(Document.art == "Bankauszug").count() == 0
    # Gegenprobe: mit dem richtigen Schlussstand geht er auf.
    out = read(db, staff, firm, JAN)
    assert out["statements"][0]["new"] == 2 and out["notes"] == []
    a = account(db, staff, firm)
    assert (a["balance"], a["until"], a["name"], a["months"]) == (D("19985.00"), date(2027, 1, 31), "Bank CHF",
                                                                 [{"month": "2027-01", "open": 2}])


def test_b2_a_gap_between_two_statements_is_named_and_can_be_filled(db, staff, firm):
    read(db, staff, firm, JAN)
    mar = auszug("2027-03-01", "2027-03-31", "21000", "21100", ntry("100", "2027-03-02", own="M1"), nr=3)
    want = "Der Auszug vom 01.02.2027 bis 28.02.2027 fehlt: der Stand springt um CHF 1'015.00."
    assert bank_file.preview(db, staff, firm.object_id, mar)["notes"] == [want]
    assert read(db, staff, firm, mar)["notes"] == [want]
    assert account(db, staff, firm)["gaps"] == [want] and account(db, staff, firm)["balance"] == D("21100.00")
    feb = auszug("2027-02-01", "2027-02-28", "19985", "21000", ntry("1015", "2027-02-10", own="F1"), nr=2)
    assert read(db, staff, firm, feb)["notes"] == []
    assert account(db, staff, firm)["gaps"] == []


def test_b2_quiet_days_are_no_gap(db, staff, firm):
    """Tage ohne Bewegung liefern viele Banken nicht – der Stand geht weiter, es fehlt nichts."""
    read(db, staff, firm, JAN)
    assert read(db, staff, firm, auszug("2027-02-10", "2027-02-10", "19985", "19990",
                                        ntry("5", "2027-02-10", own="F1"), nr=2))["notes"] == []


def test_b3_no_line_twice_same_file_and_month_over_days(db, staff, firm):
    day5 = auszug("2027-01-05", "2027-01-05", "0", "20000", ntry("20000.00", "2027-01-05", own="A1"), nr=5)
    read(db, staff, firm, day5)
    out = read(db, staff, firm, JAN)
    assert (out["statements"][0]["lines"], out["statements"][0]["new"]) == (2, 1)
    again = read(db, staff, firm, JAN)
    assert again["statements"][0]["seen"] and again["statements"][0]["new"] == 0
    assert amounts(db) == [D("20000.00"), D("-15.00")]
    assert db.query(BankStatement).count() == 2 and account(db, staff, firm)["balance"] == D("19985.00")
    # Ein Tag NACH dem Monat eingelesen, den er schon enthält: ebenso nichts Neues.
    assert read(db, staff, firm, auszug("2027-01-31", "2027-01-31", "20000", "19985",
                                        ntry("-15.00", "2027-01-31", own="A2"), nr=31))["statements"][0]["new"] == 0


def test_b3_without_a_bank_reference_two_equal_lines_stay_two(db, staff, firm):
    """Zweimal CHF 9 am selben Tag ohne Referenz sind zwei Zeilen – und bleiben es, wenn der Monat sie noch einmal bringt."""
    pair = [ntry("-9.00", "2027-01-05"), ntry("-9.00", "2027-01-05")]
    read(db, staff, firm, auszug("2027-01-05", "2027-01-05", "100", "82", *pair))
    read(db, staff, firm, auszug("2027-01-01", "2027-01-31", "100", "91", *pair, ntry("9.00", "2027-01-20")))
    assert amounts(db) == [D("-9.00"), D("-9.00"), D("9.00")]


def test_b3_the_bank_calls_a_line_differently_the_second_time(db, staff, firm):
    """Erkennt man eine Buchung nicht wieder, stünde sie doppelt – für immer (nur anfügen). Darum: abgewiesen mit Differenz."""
    read(db, staff, firm, auszug("2027-01-05", "2027-01-05", "0", "20000", ntry("20000.00", "2027-01-05", own="ANDERS"), nr=5))
    with pytest.raises(Invalid) as e:
        bank_file.preview(db, staff, firm.object_id, JAN)
    assert "passt nicht zu den früheren" in e.value.detail and "Differenz −20'000.00" in e.value.detail


SEITE1 = auszug("2027-02-01", "2027-02-28", "1000", "1400", ntry("100", "2027-02-02", own="P1"), ntry("200", "2027-02-03", own="P2"),
                ntry("100", "2027-02-04", own="P3"), nr=7, page=1, last=False)
SEITE2 = auszug("2027-02-01", "2027-02-28", "1400", "1600", ntry("-100", "2027-02-20", own="P4"), ntry("400", "2027-02-21", own="P5"),
                ntry("-100", "2027-02-22", own="P6"), nr=7, page=2)


@pytest.mark.parametrize("order", [(SEITE1, SEITE2), (SEITE2, SEITE1)])
def test_b4_two_pages_end_at_1600(db, staff, firm, order):
    """Handbuch 3.11 wörtlich – in beiden Reihenfolgen; dazwischen sagt ein Satz, welche Seite fehlt."""
    page = 2 if order[0] is SEITE1 else 1
    assert read(db, staff, firm, order[0])["notes"] == [f"Vom Auszug 01.02.2027 bis 28.02.2027 fehlt die Seite {page}."]
    assert read(db, staff, firm, order[1])["notes"] == []
    a = account(db, staff, firm)
    assert a["balance"] == D("1600.00") and sum(amounts(db)) == D("600.00")


def test_b5_a_batch_gives_a_line_each_and_b6_without_details_one(db, staff, firm):
    three = [tx("100.00", own="T1", name="A"), tx("50.00", own="T2", name="B"), tx("30.00", own="T3")]
    raw = auszug("2027-01-05", "2027-01-06", "0", "380", ntry("180.00", "2027-01-05", own="E1", txs=three),
                 ntry("200.00", "2027-01-06", own="E2"))
    read(db, staff, firm, raw)
    assert [(x.amount, camt.shown_key(x.key), x.party) for x in db.query(BankLine).order_by(BankLine.id)] == [
        (D("100.00"), "T1", "A"), (D("50.00"), "T2", "B"), (D("30.00"), "T3", None), (D("200.00"), "E2", None)]
    # Der Monat bringt dieselbe Sammelbuchung ohne Einzelheiten: nichts Neues.
    month = auszug("2027-01-01", "2027-01-31", "0", "380", ntry("180.00", "2027-01-05", own="E1"),
                   ntry("200.00", "2027-01-06", own="E2"))
    assert read(db, staff, firm, month)["statements"][0]["new"] == 0


def test_b5_what_the_details_leave_out_is_its_own_line(db, staff, firm):
    """Die Buchung zählt, nicht die Summe der Einzelheiten – sonst stimmt der Stand nicht."""
    raw = auszug("2027-01-05", "2027-01-05", "0", "178.50",
                 ntry("178.50", "2027-01-05", own="E1", txs=[tx("100.00", own="T1"), tx("80.00", own="T2")]))
    read(db, staff, firm, raw)
    assert amounts(db) == [D("100.00"), D("80.00"), D("-1.50")]
    assert db.query(BankLine.text).order_by(BankLine.id.desc()).first()[0] == rules.DIFFERENCE


def test_b7_a_reversal_is_its_own_line_and_never_a_payment(db, staff, firm):
    voucher, nr = _invoice(db, staff)
    day = date(2027, 1, 5)
    paid = tx("1037.76", own="G1", ref=_qrr(nr), name="Muster AG")
    raw = auszug("2027-01-05", "2027-01-06", "0", "0", ntry("1037.76", day, own="E1", txs=[paid]),
                 ntry("-1037.76", "2027-01-06", own="E1", txs=[tx("1037.76", own="G1", ref=_qrr(nr), name="Muster AG", ind="DBIT")
                                                                .replace("Cdtr>", "Dbtr>")], back=True))
    rows = rules.statements(raw)[0].lines
    assert [(x.amount, camt.shown_key(x.key), x.reversal, x.party) for x in rows] == [
        (D("1037.76"), "G1", False, "Muster AG"), (D("-1037.76"), "G1", True, "Muster AG")]
    out = bank_file.preview(db, staff, firm.object_id, raw)
    assert len(out["rows"]) == 1 and out["debits"] == []
    assert out["notes"] == ["Storno der Bank vom 06.01.2027: CHF −1'037.76, Muster AG. Unter «Bank» als "
                            "«Zurückgekommen» erklären: was damit bezahlt war, ist danach wieder offen."]


# ── Eine Buchung, ein Schlüssel: Zahlung und Zeile, in jeder Datei ───────────────────────────────────

def _together(*raws):
    """Mehrere Auszüge in einer Datei."""
    parts = [re.search(r"<Stmt>.*</Stmt>", r.decode(), re.S).group(0) for r in raws]
    return raws[0].decode().replace(parts[0], "".join(parts)).encode()


def _paid(nr, day, amount, own):
    return ntry(amount, day, own=own, txs=[tx(amount, ref=_qrr(nr), own=f"T{own}", name="Muster AG")])


def _booked_like_the_bank(db, staff, firm, amounts_):
    """Je Bankzeile genau eine Zahlung mit ihrem Schlüssel, und nichts bleibt zu klären."""
    lines = {x.key: x.amount for x in db.query(BankLine)}
    paid = {e.reference: payments.gross_of(payments.lines_by_event(db, [e])[e.id])
            for e in db.query(MoneyEvent).filter(MoneyEvent.kind == money.PAYMENT)}
    assert sorted(lines.values()) == sorted(map(D, amounts_)) and paid == lines
    assert bank_explain.open_lines(db, firm.object_id) == []
    assert [f.violations for f in invariants.run(db, only={"I39", "I40", "I41"}) if not f.ok] == []


def test_overlapping_statements_in_one_file_book_each_payment_once(db, staff, firm):
    """Bug-Form: gezählt wurde je Datei – die Gutschrift, die zwei Auszüge nennen, war zweimal bezahlt."""
    _, nr = _invoice(db, staff)
    first, second = _paid(nr, "2026-11-10", "100.00", "A"), _paid(nr, "2026-11-11", "50.00", "B")
    raw = _together(auszug("2026-11-01", "2026-11-10", "0", "100.00", first),
                    auszug("2026-11-10", "2026-11-11", "0", "150.00", first, second, nr=2))
    assert [r["state"] for r in bank_file.preview(db, staff, firm.object_id, raw)["rows"]] == ["matched"] * 2
    assert read(db, staff, firm, raw)["booked"] == 2
    _booked_like_the_bank(db, staff, firm, ["100.00", "50.00"])
    assert read(db, staff, firm, raw, "nochmals.xml")["booked"] == 0


@pytest.mark.parametrize("amounts_", [("100.00", "50.00"), ("50.00", "50.00")])
def test_one_reference_on_two_days_is_two_payments_in_any_file(db, staff, firm, amounts_):
    """Dieselbe Referenz an zwei Tagen, in zwei Tagesauszügen einer Datei; danach der Monat in anderer Reihenfolge und die Anzeige."""
    _, nr = _invoice(db, staff)
    a, b = (_paid(nr, f"2026-11-1{i}", x, "S") for i, x in enumerate(amounts_))
    total = str(sum(map(D, amounts_)))
    raw = _together(auszug("2026-11-10", "2026-11-10", "0", amounts_[0], a), auszug("2026-11-11", "2026-11-11", amounts_[0], total, b, nr=2))
    assert read(db, staff, firm, raw)["booked"] == 2
    _booked_like_the_bank(db, staff, firm, amounts_)
    assert read(db, staff, firm, auszug("2026-11-01", "2026-11-30", "0", total, b, a, nr=3), "monat.xml")["booked"] == 0
    assert read(db, staff, firm, _notice(b, a), "anzeige.xml")["booked"] == 0
    _booked_like_the_bank(db, staff, firm, amounts_)


def _notice(*entries):
    """Eine Anzeige camt.054 mit denselben Buchungen."""
    return (f'<?xml version="1.0"?><Document xmlns="urn:iso:std:iso:20022:tech:xsd:camt.054.001.08"><BkToCstmrDbtCdtNtfctn><Ntfctn>'
            f'<Acct><Id><IBAN>{IBAN}</IBAN></Id></Acct>{"".join(entries)}</Ntfctn></BkToCstmrDbtCdtNtfctn></Document>').encode()


def test_the_notice_first_then_the_statement(db, staff, firm):
    """Zuerst camt.054, dann der Auszug: die Zahlung steht an ihrer Zeile, nichts ist doppelt."""
    _, nr = _invoice(db, staff)
    twins = [tx("100.00", ref=_qrr(nr), own="S", name="A"), tx("100.00", ref=_qrr(nr), own="S", name="B"), tx("40.00", ref=_qrr(nr), own="S")]
    entry, turned = (ntry("240.00", "2026-11-05", own="E1", txs=t) for t in (twins, twins[::-1]))
    assert read(db, staff, firm, _notice(entry), "anzeige.xml")["booked"] == 3
    assert read(db, staff, firm, auszug("2026-11-01", "2026-11-30", "0", "240.00", turned))["booked"] == 0
    _booked_like_the_bank(db, staff, firm, ["100.00", "100.00", "40.00"])


def test_a_known_reference_with_another_day_asks_first(db, staff, firm):
    """Die Bank nennt eine gebuchte Referenz mit anderem Tag: dieselbe Zahlung oder eine zweite? Ein Mensch entscheidet, gebucht wird nichts."""
    _, nr = _invoice(db, staff)
    a, b = _paid(nr, "2026-11-10", "100.00", "S"), _paid(nr, "2026-11-11", "100.00", "S")
    read(db, staff, firm, _notice(a), "a.xml")
    row, = bank_file.preview(db, staff, firm.object_id, _notice(b))["rows"]
    assert row["state"] == "maybe" and "«TS»" in row["reason"] and "~" not in row["reason"]
    assert read(db, staff, firm, _notice(b), "b.xml")["booked"] == 0
    # Stehen beide in derselben Datei, sind es zwei.
    assert [r["state"] for r in bank_file.preview(db, staff, firm.object_id, _notice(a, b))["rows"]] == ["known", "matched"]
    assert bank_file.book(db, staff, firm.object_id, _notice(b), "b.xml", also=[row["key"]])["booked"] == 1


def test_b8_a_foreign_account_is_refused(db, staff, firm):
    raw = JAN.replace(IBAN.encode(), OTHER.encode())
    with pytest.raises(Invalid) as e:
        read(db, staff, firm, raw)
    assert e.value.field == "file" and "CH56 0483 5012 3456 7800 9 gehört nicht zu dieser Gesellschaft" in e.value.detail
    # Auch die Anzeige camt.054 eines fremden Kontos: sie buchte sonst fremdes Geld.
    from tests.test_bankdatei import _camt054, _entry, _tx
    with pytest.raises(Invalid):
        read(db, staff, firm, _camt054(_entry("5", [_tx("5")])).replace(IBAN.encode(), OTHER.encode()))
    # Gegenprobe: hinterlegt nimmt die Gesellschaft es an.
    bank.add_account(db, staff, firm.object_id, "CH56 0483 5012 3456 7800 9", "CHF")
    assert read(db, staff, firm, raw)["statements"][0]["new"] == 2


def test_b9_pending_is_not_booked(db, staff, firm):
    raw = auszug("2027-01-05", "2027-01-05", "0", "5", ntry("5", "2027-01-05", own="E1"),
                 ntry("99", "2027-01-05", own="E2", status="PDNG"))
    read(db, staff, firm, raw)
    assert amounts(db) == [D("5.00")]


def test_b10_an_eur_account_has_its_own_balance_in_eur(db, staff, firm):
    bank.add_account(db, staff, firm.object_id, OTHER, "EUR")
    read(db, staff, firm, JAN)
    eur = auszug("2027-01-01", "2027-01-31", "0", "925", ntry("925", "2027-01-08", own="A1", ccy="EUR"), iban=OTHER, ccy="EUR")
    read(db, staff, firm, eur)
    assert account(db, staff, firm)["balance"] == D("19985.00")
    a = account(db, staff, firm, "EUR")
    assert (a["name"], a["balance"]) == ("Bank EUR", D("925.00"))
    # Der Auszug in CHF zu einem Konto in EUR: abgewiesen.
    with pytest.raises(Invalid) as e:
        read(db, staff, firm, JAN.replace(IBAN.encode(), OTHER.encode()))
    assert "führen wir in EUR" in e.value.detail


# ---------------------------------------------------------------------------
# Rund herum
# ---------------------------------------------------------------------------

def test_a_payment_booked_from_the_file_shows_at_its_line(db, staff, firm):
    voucher, nr = _invoice(db, staff)
    raw = auszug("2026-12-20", "2026-12-20", "0", "1037.76",
                 ntry("1037.76", "2026-12-20", own="E1", txs=[tx("1037.76", own="G1", ref=_qrr(nr))]))
    assert read(db, staff, firm, raw)["booked"] == 1
    event = db.query(MoneyEvent).filter(MoneyEvent.reference.startswith("G1" + camt.MARK)).one()
    row, = bank_explain.lines(db, staff, firm.object_id, account(db, staff, firm)["id"], "2026-12")
    assert row["journal_no"] == event.journal_no and row["amount"] == D("1037.76")
    assert bank_explain.lines(db, staff, firm.object_id, account(db, staff, firm)["id"], "2026-11") == []
    assert payments.balance_of(db, voucher).open == 0


def test_only_the_admin_sees_the_bank_the_office_reads_files_in(db, staff, firm):
    clerk = new_person(db, "employee", email="buero@example.test")
    clerk.competences = [comp.BUERO]
    db.flush()
    assert read(db, clerk, firm, JAN)["statements"][0]["new"] == 2
    acc = account(db, staff, firm)["id"]
    for call in (lambda: bank.view(db, clerk, firm.object_id), lambda: bank_explain.lines(db, clerk, firm.object_id, acc, "2027-01"),
                 lambda: bank.add_account(db, clerk, firm.object_id, OTHER, "CHF"),
                 lambda: bank.remove_account(db, clerk, firm.object_id, acc)):
        with pytest.raises(Forbidden):
            call()
    assert {"bank_accounts", "bank_statements", "bank_lines"} <= history.ADMIN_ONLY
    logged = db.execute(text("SELECT changes::text FROM log WHERE table_name IN ('bank_lines', 'bank_statements')")).scalars().all()
    assert logged and not any("Stammkapital" in x or "20000" in x or "19985" in x for x in logged)


def test_accounts_iban_rules_and_starting_over(db, staff, firm):
    nr = firm.object_id
    for iban, word in ((QR, "QR-IBAN"), ("CH9300762011623852958", "Prüfziffer"), ("", "fehlt")):
        with pytest.raises(Invalid) as e:
            bank.add_account(db, staff, nr, iban, "CHF")
        assert e.value.field == "iban" and word in e.value.detail
    bank.add_account(db, staff, nr, OTHER, "CHF")
    with pytest.raises(Conflict):
        bank.add_account(db, staff, nr, OTHER, "CHF")
    read(db, staff, firm, JAN)
    bank.remove_account(db, staff, nr, account_of(db, IBAN).id)
    assert read(db, staff, firm, JAN)["statements"][0]["new"] == 2          # neues Konto, von vorn
    assert db.query(BankAccount).filter(BankAccount.iban == IBAN).count() == 2


def account_of(db, iban):
    return db.query(BankAccount).filter(BankAccount.iban == iban, BankAccount.is_active).one()


def test_the_file_of_a_statement_is_frozen_and_lines_never_change(db, staff, firm):
    out = read(db, staff, firm, JAN)
    doc = db.query(Document).filter(Document.object_id == out["document_object_id"]).one()
    assert "Zeilen in der Bank" in (documents.frozen_problem(db, doc) or "")
    with pytest.raises(Exception, match="nie geändert"):
        db.execute(text("UPDATE bank_lines SET amount = 1"))


def test_the_routes(db, staff, firm, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: staff
    try:
        http = TestClient(app)
        base = f"/api/v1/erp/companies/{firm.object_id}"
        assert http.get(f"{base}/bank").json()["accounts"] == []
        sent = http.post(f"{base}/bank-file", files={"file": ("a.xml", JAN, "application/xml")})
        assert sent.status_code == 200 and sent.json()["statements"][0]["closing"] == "19985.00"
        a, = http.get(f"{base}/bank").json()["accounts"]
        rows = http.get(f"{base}/bank/accounts/{a['id']}/lines", params={"month": "2027-01"}).json()["lines"]
        assert [(r["text"], r["amount"]) for r in rows] == [("Kontogebühr", "-15.00"), ("Stammkapital", "20000.00")]
        bad = http.get(f"{base}/bank/accounts/{a['id']}/lines", params={"month": "2027-13"})
        assert bad.status_code == 400 and bad.json()["field"] == "month"
        wrong = http.post(f"{base}/bank/accounts", json={"iban": QR, "currency": "CHF"})
        assert wrong.status_code == 400 and wrong.json()["field"] == "iban"
        assert http.delete(f"{base}/bank/accounts/{a['id']}").json()["accounts"] == []
    finally:
        app.dependency_overrides.clear()


def test_i39_the_lines_add_up_to_the_balance(db, staff, firm):
    """Die Invariante – und ihre Gegenprobe: eine Zeile an der Datenbank vorbei macht sie rot."""
    read(db, staff, firm, JAN)
    check = next(c for c in invariants.CHECKS if c.key == "I39")
    assert check.fn(db) == []
    db.execute(text("INSERT INTO bank_lines (account_id, statement_id, entry, position, key, booked_on, value_on, amount, reversal) "
                    "SELECT account_id, id, 'x', 1, 'x', end_on, end_on, 1, false FROM bank_statements"))
    assert check.fn(db)


# ── Dieselbe Zahlung unter anderem Schlüssel ──────────────────────────────────────────────────────

def test_a_payment_the_bank_names_differently_asks_first(db, staff, firm):
    """Die Referenz der einzelnen Zahlung steht nur in der Anzeige: ihr Schlüssel ist ein anderer als im Auszug. Bug-Form: solange die
    Rechnung offen war, buchte der Auszug dieselbe Zahlung noch einmal."""
    _, nr = _invoice(db, staff)
    day = "2026-11-05"
    a, b = (ntry("100.00", day, own=own, txs=[tx("100.00", ref=_qrr(nr), own=t, name="A")]) for own, t in (("E1", "T1"), ("E2", "T2")))
    plain = [ntry("100.00", day, own=own, txs=[tx("100.00", ref=_qrr(nr), name="A")]) for own in ("E1", "E2")]
    assert read(db, staff, firm, _notice(a), "a.xml")["booked"] == 1
    asked = bank_file.book(db, staff, firm.object_id, auszug("2026-11-01", "2026-11-10", "0", "200.00", *plain), "m.xml")
    # Eine der zwei ist schon gebucht: eine Frage, nicht zwei.
    assert [r["state"] for r in asked["rows"]] == ["maybe", "matched"] and "Bankdatei" in asked["rows"][0]["reason"]
    # Stehen beide Schlüssel in derselben Datei, sind es zwei Zahlungen; ein anderer Tag auch.
    late = ntry("100.00", "2026-11-06", own="E3", txs=[tx("100.00", ref=_qrr(nr), own="T3", name="A")])
    assert [r["state"] for r in bank_file.preview(db, staff, firm.object_id, _notice(late))["rows"]] == ["matched"]
    assert [r["state"] for r in bank_file.preview(db, staff, firm.object_id, _notice(a, plain[1], b))["rows"]] == ["known", "known", "matched"]


def test_a_spread_batch_asks_when_its_details_arrive(db, staff, firm):
    """Die Sammelzeile des Auszugs ist auf zwei Rechnungen verteilt, danach kommt die Anzeige mit den Einzelheiten."""
    (v1, n1), (v2, n2) = _invoice(db, staff), _invoice(db, staff)
    day, sums = "2026-11-05", [payments.balance_of(db, v1).open, D("40.00")]
    total = str(sum(sums))
    read(db, staff, firm, auszug("2026-11-01", "2026-11-10", "0", total, ntry(total, day, own="S1")))
    line = db.query(BankLine).one()
    bank_explain.explain(db, staff, firm.object_id, line.id, bank_explain.Ask(
        word="invoice", events=[], pays=[{"voucher": v.id, "bill": None} for v in (v1, v2)]))
    details = [tx(str(x), ref=_qrr(n), own=f"T{n}", name="A") for x, n in zip(sums, (n1, n2))]
    out = bank_file.book(db, staff, firm.object_id, _notice(ntry(total, day, own="S1", txs=details)), "e.xml")
    assert out["booked"] == 0 and [r["state"] for r in out["rows"]] == ["unmatched", "maybe"]


def test_a_month_in_another_order_is_the_same_month_without_references(db, staff, firm):
    """Ohne Referenz der Bank zählt eine gleiche Einzelheit («-2»); an der Buchung selbst zählt sie nicht mit."""
    day = "2026-11-05"
    one = ntry("100.00", day, txs=[tx("100.00", name="A")])
    two = ntry("150.00", day, txs=[tx("100.00", name="A"), tx("50.00", name="B")])
    period = ("2026-11-01", "2026-11-10", "0", "250.00")
    read(db, staff, firm, auszug(*period, one, two))
    keys = sorted(x.key for x in db.query(BankLine))
    again = auszug(*period, two, one, ident="Monat")
    assert read(db, staff, firm, again, "monat.xml")["statements"][0]["new"] == 0
    assert sorted(x.key for x in rules.statements(again)[0].lines) == keys and len(set(keys)) == 3


def test_a_reference_typed_by_hand_after_the_file_is_known(db, staff, firm):
    """Die Bankdatei buchte «TT77»; von Hand mit derselben Referenz ist es dieselbe Zahlung."""
    voucher, nr = _invoice(db, staff)
    read(db, staff, firm, _notice(_paid(nr, "2026-11-05", "100.00", "T77")))
    with pytest.raises(Conflict) as e:
        payments.record(db, staff, voucher, day=date(2026, 11, 5), amount=D("100.00"), method="bank", reference="TT77")
    assert e.value.field == "reference" and "«TT77»" in e.value.detail
    payments.record(db, staff, voucher, day=date(2026, 11, 5), amount=D("100.00"), method="bank", reference="TT7",
                    sure=True)


def test_without_references_the_running_number_of_the_file_is_no_key_but_the_account_is(db, staff, firm):
    """Eine Bank nummeriert die Buchungen je Datei (``NtryRef``): dieselbe hiess im Monatsauszug anders und war doppelt. Zwei Konten mit
    derselben Bewegung sind dagegen zwei Buchungen: die zweite galt als schon gebucht."""
    _, nr = _invoice(db, staff)
    a, b = (ntry("100.00", d, txs=[tx("100.00", ref=_qrr(nr), name="A")]) for d in ("2026-11-04", "2026-11-05"))
    count = lambda entry, n: entry.replace("<Ntry>", f"<Ntry><NtryRef>{n}</NtryRef>")  # noqa: E731
    assert read(db, staff, firm, auszug("2026-11-05", "2026-11-05", "100.00", "200.00", count(b, 1)))["booked"] == 1
    month = auszug("2026-11-04", "2026-11-05", "0", "200.00", count(a, 1), count(b, 2), ident="Monat")
    assert read(db, staff, firm, month, "m.xml")["booked"] == 1
    bank.add_account(db, staff, firm.object_id, OTHER, "CHF")
    other = auszug("2026-11-05", "2026-11-05", "0", "100.00", count(b, 1), iban=OTHER)
    assert [r["state"] for r in bank_file.preview(db, staff, firm.object_id, other)["rows"]] == ["maybe"]
