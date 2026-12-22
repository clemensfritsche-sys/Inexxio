"""►►► **Geld im Neubau (E2 «Rechnung stellen»)** – R1, R4, R5, R59, R60, R63, R66, R68, R77, L5;
Tore T7 und T13. ◄◄◄

Je Regel ein Test und eine Gegenprobe: ein Wächter, der nie anschlägt, ist von einem kaputten nicht
zu unterscheiden. Aufträge entstehen hier direkt über die Modelle (Vorlage + Fassung + Auftrag) –
die Dienste dafür baut ein anderer Teil von E2."""

from __future__ import annotations

import ast
import pathlib
import re
import threading
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.core import clock, locks
from app.core.actor import act
from app.core.auth import get_current_user
from app.core.database import get_db
from app.domain import competences as comp
from app.domain import communication as dc
from app.domain import gates, money
from app.domain.errors import Conflict, Invalid
from app.main import app
from app.models import (Document, DocumentRef, MailLink, MoneyEvent, MoneyLine, Order, Period,
                        Template, Version)
from app.schemas.communication import MessageIn
from app.schemas.money import LineIn, LinePatch, ServiceIn
from app.services import (communication, documents, invoices, journal, log, mail_link, mailbox,
                          objects, periods, sites)
from app.services import money as beleg
from tests import invariants
from tests.factories import house, new_person, party
from tests.runner import session

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
AT_END = {"billing": "at_end"}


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


def make_order(db, staff, *, content=None, customer=None) -> Order:
    """Vorlage + Fassung + Auftrag – direkt über die Modelle."""
    tpl = Template(object_id=objects.next_object_id(db, "template"), name="Service Regie")
    db.add(tpl)
    db.flush()
    ver = Version(thing_object_id=tpl.object_id, n=1, name=tpl.name, content=content or AT_END,
                  reason="Erste Fassung", released_by=staff.id)
    db.add(ver)
    db.flush()
    who = customer or party(db, "Kunde")
    order = Order(object_id=objects.next_object_id(db, "order"), version_id=ver.id,
                  party_object_id=who.object_id,
                  company_object_id=sites.find_operator(db).object_id, title="Kran Halle 2",
                  business=who.company_object_id is not None)
    db.add(order)
    db.flush()
    return order


def line(kind="service", text="Monteur", quantity="2", price="120.00", **kw) -> LineIn:
    return LineIn(kind=kind, text=text, quantity=quantity, price=price, **kw)


# ---------------------------------------------------------------------------
# MWST-Soll gegen domain/money (der Adapter steht in money_cases/neu.py)
# ---------------------------------------------------------------------------

def test_the_vat_soll_runs_against_domain_money():
    """Das MWST-Soll rechnet über ``domain/money`` (``money_cases/neu``), nicht über die alte
    Bibliothek – Gegenprobe: eine andere Rundung macht den Fall rot."""
    from tests.money_cases import neu
    assert neu.money is money
    rows = money.split([("normal", Decimal("100.05"))], "CHF", date(2026, 6, 1))
    assert rows[0]["tax"] == "8.10"                       # 100.05 × 8.1 % = 8.104 → 8.10
    assert money.tax_on(Decimal("100.05"), Decimal("8.1"), "CHF") == Decimal("8.10")
    assert money.tax_on(Decimal("0.62"), Decimal("8.1"), "CHF") == Decimal("0.05")   # 0.0502 → 0.05


def test_rates_follow_the_service_date_and_one_rounding():
    """R63: der Satz gilt nach dem Leistungsdatum; vor dem ersten Stichtag keiner."""
    assert money.rate_of("normal", date(2023, 12, 31)) == Decimal("7.70")
    assert money.rate_of("normal", date(2024, 1, 1)) == Decimal("8.10")
    with pytest.raises(ValueError):
        money.rate_of("normal", date(2017, 1, 1))
    assert money.rate_problem("normal", date(2023, 12, 1), date(2024, 1, 31))
    assert money.rate_problem("normal", date(2024, 1, 1), date(2024, 1, 31)) is None
    from app.domain import voucher as vo
    assert vo._row.__code__.co_names.count("tax_on") == 1, "voucher rundet über money.tax_on"


# ---------------------------------------------------------------------------
# Positionen
# ---------------------------------------------------------------------------

def test_a_line_gets_its_code_from_the_place_and_only_chf_and_eur_are_sold(db, staff):
    """Der Code folgt dem Ort der Leistung (Inland: normal; Ware nach DE: Ausfuhr, fest – kein Inlandsatz);
    verkauft wird seit E5b-1 in CHF oder EUR (W1, der QR-Zahlteil kennt nur sie) – eine andere Währung nie."""
    order = make_order(db, staff)
    ln = beleg.add_line(db, order.object_id, line())
    assert ln.tax_code == "normal"
    abroad = make_order(db, staff, customer=party(db, "Kunde DE", country="DE", zip_code="80331"))
    assert beleg.add_line(db, abroad.object_id, line(kind="goods")).tax_code == "export"
    with pytest.raises(Invalid) as e:
        beleg.add_line(db, abroad.object_id, line(kind="goods", tax_code="normal"))
    assert "Ort der Leistung" in e.value.detail and e.value.field == "tax_code"
    assert money.currency_problem("EUR") is None and "CHF oder EUR" in money.currency_problem("USD")


def test_lines_change_and_drop_softly(db, staff):
    order = make_order(db, staff)
    ln = beleg.add_line(db, order.object_id, line())
    beleg.change_line(db, order.object_id, ln.id, LinePatch(price="99.50"))
    assert ln.price == Decimal("99.50")
    beleg.drop_line(db, order.object_id, ln.id)
    assert ln.is_active is False
    assert beleg.view(db, order.object_id)["lines"] == []


# ---------------------------------------------------------------------------
# T7 und R68
# ---------------------------------------------------------------------------

def test_t7_a_zero_price_without_reason_holds_with_its_sentence(db, staff, monkeypatch):
    """R68 · T7: Preis 0 ohne Grund → «Rechnung stellen» hält mit dem Satz; Gegenprobe: Tor aus →
    die Rechnung ginge durch."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line(price="0"))
    view = beleg.view(db, order.object_id)
    assert not view["may_issue"] and "Preis 0" in view["why"]
    with pytest.raises(Invalid) as e:
        invoices.release(db, staff, order.object_id, ServiceIn())
    assert "Preis 0" in e.value.detail
    monkeypatch.setattr(gates, "OFF", {"T7"})
    event, _ = invoices.release(db, staff, order.object_id, ServiceIn())
    assert event.kind == money.INVOICE


def test_t7_a_version_without_invoice_at_end_does_not_invoice(db, staff, monkeypatch):
    order = make_order(db, staff, content={"billing": "none"})
    beleg.add_line(db, order.object_id, line())
    assert gates.check("T7", beleg.content_of(db, order), []) == \
        "Die Fassung dieses Auftrags stellt keine Rechnung (Verrechnung «Keine Rechnung»)."
    with pytest.raises(Invalid):
        invoices.release(db, staff, order.object_id, ServiceIn())
    with gates.off("T7"):
        assert invoices.release(db, staff, order.object_id, ServiceIn())[0].journal_no >= 1


def test_a_zero_invoice_with_reason_gets_paper_and_number(db, staff):
    """Auch eine Rechnung über 0 (Garantie) bekommt Papier und Nummer – ohne Zahlteil."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line(price="0", zero_reason="garantie"))
    event, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    assert doc.object_id and event.document_id == doc.id
    html = documents.raw_of(db, doc).decode()
    assert objects.obj_nr(doc.object_id) in html and "Zahlteil" not in html
    assert db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id).count() == 0


# ---------------------------------------------------------------------------
# Freigabe: R1, R4, R5, R59, R60
# ---------------------------------------------------------------------------

def test_release_writes_number_paper_document_event_and_lines_in_one_go(db, staff):
    """R1: die Rechnungsnummer ist die Objektnummer des Papiers und steht darauf; das Dokument hängt
    im Feld ``money.invoice`` am Auftrag; das Geldereignis trägt Journal, Periode, Belegdatum."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())                     # 240.00 normal
    beleg.add_line(db, order.object_id, line(text="Buch", quantity="1", price="10.00",
                                             tax_code="reduced"))
    event, doc = invoices.release(db, staff, order.object_id, ServiceIn())
    nr = objects.obj_nr(doc.object_id)
    html = documents.raw_of(db, doc).decode()
    assert f"Nr. {nr}" in html and invoices.NO_NUMBER not in html
    assert doc.art == "Rechnung" and objects.resolve_object_type(db, doc.object_id) == "document"
    assert db.query(DocumentRef).filter(DocumentRef.document_id == doc.id,
                                        DocumentRef.object_id == order.object_id,
                                        DocumentRef.field == invoices.FIELD).count() == 1
    assert event.period == periods.month_of(event.doc_date) and event.document_id == doc.id
    got = {ml.tax_code: (ml.rate, ml.net, ml.tax) for ml in
           db.query(MoneyLine).filter(MoneyLine.money_event_id == event.id)}
    assert got == {"normal": (Decimal("8.10"), Decimal("240.00"), Decimal("19.44")),
                   "reduced": (Decimal("2.60"), Decimal("10.00"), Decimal("0.26"))}
    with pytest.raises(Conflict):                                   # Einzel: eine je Auftrag
        invoices.release(db, staff, order.object_id, ServiceIn())
    with pytest.raises(Conflict):                                   # R60: Positionen eingefroren
        beleg.add_line(db, order.object_id, line())


def test_r4_the_invoice_number_has_no_dash(db, staff):
    """R4: ein Strich nach einer Nummer heisst Fassung – die Rechnungsnummer trägt keinen.
    Gegenprobe: ``version_nr`` mit Fassung trägt ihn."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    out = invoices.issued_out(db, invoices.release(db, staff, order.object_id, ServiceIn())[0])
    assert re.fullmatch(r"\d{9}", out["number"])
    assert "-" in objects.version_nr(order.object_id, 1)


def test_the_preview_draws_no_number(db, staff):
    """Die Vorschau zieht keine Nummer (die Sequenz steht still) und speichert nichts."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    before = db.execute(text("SELECT last_value FROM object_id_seq")).scalar()
    out = invoices.preview(db, order.object_id, ServiceIn())
    assert invoices.NO_NUMBER in out["html"] and out["number"] is None
    assert db.execute(text("SELECT last_value FROM object_id_seq")).scalar() == before
    assert db.query(MoneyEvent).filter(MoneyEvent.company_object_id == order.company_object_id,
                                       MoneyEvent.voucher_id.isnot(None)).count() == \
        len(beleg.issued(db, beleg.voucher_of(db, order)))
    # Gegenprobe: die Freigabe zieht eine
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert db.execute(text("SELECT last_value FROM object_id_seq")).scalar() > before


def test_the_paper_says_the_term_once_and_the_service_day_is_the_invoice_day(db, staff):
    """Die Frist steht nur als «Zahlbar bis» (keine Zeile «Zahlungsfrist» daneben, Inhaber 19.12.2026);
    ohne Wahl ist das Leistungsdatum das Rechnungsdatum."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    html = invoices.preview(db, order.object_id, ServiceIn())["html"]
    assert "Zahlbar bis" in html and 'class="terms"' not in html and "Tage netto" not in html
    assert "Leistungsdatum" in html and "Leistungszeitraum" not in html


def test_an_invoice_paper_is_never_replaced_or_deleted(db, staff):
    """R60: das Rechnungspapier wird nie abgelöst und nie gelöscht; Gegenprobe: ein gewöhnliches
    Papier lässt sich ablösen."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    _, paper = invoices.release(db, staff, order.object_id, ServiceIn())
    assert documents.frozen_problem(db, paper)
    assert documents.delete_problem(db, paper)
    plain, _ = documents.file(db, raw=b"<p>gewoehnlich</p>", filename="a.html", mime="text/html",
                              art="Brief", name="Brief", source="file", refs=[], actor=staff)
    assert documents.frozen_problem(db, plain) is None


def test_invariant_one_paper_one_event_and_a_gapless_journal(db, staff):
    """Invarianten I17 (Journal lückenlos je Gesellschaft) und I18 (Rechnungspapier ↔
    Geldereignis 1:1). Gegenprobe: ein Rechnungspapier ohne Geldereignis wird gemeldet."""
    for _ in range(2):
        order = make_order(db, staff)
        beleg.add_line(db, order.object_id, line())
        invoices.release(db, staff, order.object_id, ServiceIn())
    found = {f.check.key: f for f in invariants.run(db, only={"I17", "I18"})}
    assert found["I17"].ok and found["I18"].ok, found
    bare = make_order(db, staff)
    loose, _ = documents.file(db, raw=b"<p>lose Rechnung</p>", filename="r.html",
                              mime="text/html", art="Rechnung", name="lose", source="invoice",
                              refs=[documents.RefIn(object_id=bare.object_id,
                                                    field=invoices.FIELD)], actor=staff)
    [i18] = invariants.run(db, only={"I18"})
    assert not i18.ok and str(loose.object_id) in " ".join(i18.violations)


def test_invariant_journal_gap_is_seen(db, staff):
    """Gegenprobe I17: eine Lücke im Journal wird gemeldet."""
    company = sites.find_operator(db).object_id
    first = journal.next_number(db, company)
    db.add(MoneyEvent(journal_no=first + 1, company_object_id=company, kind="payment", method="bank",
                      doc_date=date(2026, 12, 1), tax_point=date(2026, 12, 1),
                      period=date(2026, 12, 1), currency="CHF"))
    db.flush()
    [i17] = invariants.run(db, only={"I17"})
    assert not i17.ok


# ---------------------------------------------------------------------------
# Journal unter Gleichzeitigkeit (R5)
# ---------------------------------------------------------------------------

def _book_in_parallel(company: int, n: int = 2, *, read_together: bool = False
                      ) -> list[BaseException]:
    """``n`` Sitzungen buchen gleichzeitig. ``read_together`` (nur ohne Sperre – mit Sperre wäre
    es ein Deadlock): alle lesen ihre Nummer, bevor eine schreibt – die Lage, die die Sperre
    verhindert, ohne Zufall."""
    errors: list[BaseException] = []
    barrier, read = threading.Barrier(n), threading.Barrier(n)

    def one():
        s = session()
        try:
            act(s, "system", None, "test")
            barrier.wait()
            no = journal.next_number(s, company)
            if read_together:
                read.wait(10)
            s.add(MoneyEvent(journal_no=no, company_object_id=company, kind="payment", method="bank",
                             doc_date=date(2026, 12, 1), tax_point=date(2026, 12, 1),
                             period=date(2026, 12, 1), currency="CHF"))
            s.commit()
        except BaseException as exc:            # noqa: BLE001 – der Test zählt sie
            errors.append(exc)
            s.rollback()
        finally:
            s.close()
    threads = [threading.Thread(target=one) for _ in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    return errors


def _cleanup(company: int) -> None:
    s = session()
    s.execute(text("SET LOCAL session_replication_role = replica"))
    s.execute(text("DELETE FROM money_events WHERE company_object_id = :c"), {"c": company})
    s.execute(text("DELETE FROM objects WHERE object_id = :c"), {"c": company})
    s.commit()
    s.close()


def _fresh_company() -> int:
    s = session()
    company = objects.next_object_id(s, "organization")
    s.commit()
    s.close()
    return company


def test_journal_numbers_stay_gapless_when_two_book_at_once():
    """R5: zwei gleichzeitig → 1 und 2. Gegenprobe ohne Sperre: dieselbe Nummer zweimal – der
    eindeutige Index schlägt an."""
    company = _fresh_company()
    try:
        assert _book_in_parallel(company) == []
        s = session()
        got = sorted(n for (n,) in s.query(MoneyEvent.journal_no)
                     .filter(MoneyEvent.company_object_id == company))
        s.close()
        assert got == [1, 2]
    finally:
        _cleanup(company)


def test_journal_without_the_lock_collides(monkeypatch):
    company = _fresh_company()
    monkeypatch.setattr(locks, "xact", lambda *a, **kw: None)
    try:
        errors = _book_in_parallel(company, read_together=True)
        assert any(isinstance(e, IntegrityError) for e in errors), errors
    finally:
        _cleanup(company)


# ---------------------------------------------------------------------------
# T13 und R66
# ---------------------------------------------------------------------------

def test_t13_a_closed_period_moves_the_booking_and_the_gate_holds(db, staff, monkeypatch):
    """R66: ist der Monat des Belegdatums zu, gilt die nächste offene Periode (Belegdatum bleibt).
    T13: was dennoch in eine geschlossene fiele, hält mit Satz; Gegenprobe: Tor aus → ginge durch."""
    company = sites.find_operator(db).object_id
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    today = clock.today()
    end = periods._next_month(today) - timedelta(days=1)
    periods.close(db, staff, company, end)
    event, _ = invoices.release(db, staff, order.object_id, ServiceIn())
    assert event.doc_date.month == today.month and event.period == periods._next_month(today)
    why = gates.check("T13", end, periods.month_of(today))
    assert why and "abgeschlossen" in why
    with pytest.raises(Conflict) as e:
        gates.require("T13", end, periods.month_of(today))
    assert e.value.code == "gate_T13"
    monkeypatch.setattr(gates, "OFF", {"T13"})
    assert gates.check("T13", end, periods.month_of(today)) is None


def test_periods_close_only_forward_and_only_the_admin(db, staff, make_person):
    from app.domain.errors import Forbidden
    company = sites.find_operator(db).object_id
    periods.close(db, staff, company, date(2026, 11, 30))
    with pytest.raises(Conflict):
        periods.close(db, staff, company, date(2026, 10, 31))
    with pytest.raises(Conflict):
        periods.close(db, staff, company, date(2026, 12, 15))
    with pytest.raises(Forbidden):
        periods.close(db, make_person("employee"), company, date(2026, 12, 31))
    assert db.query(Period).filter(Period.company_object_id == company).count() == 1


# ---------------------------------------------------------------------------
# R59 · R77 · L5 – am Code
# ---------------------------------------------------------------------------

def _writers(name: str) -> set[str]:
    """Die Module unter ``app/``, die ``name(…)`` bauen (ein Modell anlegen)."""
    out = set()
    for path in APP.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == name:
                out.add(str(path.relative_to(APP)))
    return out


def test_r59_money_is_written_at_one_place():
    """R59: Geldereignisse und Geldzeilen entstehen nur in ``services/invoices`` (Rechnung),
    ``services/payments`` (Zahlung, Ausgleich, Gegenbuchung – E3) und ``services/expenses``
    (Lieferantenrechnung – E6-1), das Geldereignis des Lohns (ohne Geldzeilen) in ``services/pay_journal`` (E7), das der
    Abschreibung in ``services/assets`` (E14);
    Beträge an Positionen nur in ``services/money`` und (Positionen einer Lieferantenrechnung) ``services/expenses``.
    Gegenprobe: der Sucher findet die Stelle, die es gibt."""
    money_writers = {"services/invoices.py", "services/payments.py", "services/expenses.py"}
    assert _writers("MoneyEvent") == money_writers | {"services/pay_journal.py", "services/assets.py"}
    assert _writers("MoneyLine") == money_writers
    assert _writers("VoucherLine") == {"services/money.py", "services/expenses.py"}
    assert _writers("NoSuchModel") == set()


def test_r77_no_account_in_the_core():
    """R77: der Kern kennt kein Konto (Kontierung ist Sache der Buchhaltung) – keine Spalte
    ``account``/``konto`` an Beleg, Geld, Auftrag. Gegenprobe: das Muster greift an einem Namen."""
    from app.core.database import Base
    pattern = re.compile(r"account|konto|ledger", re.I)
    cols = [f"{t.name}.{c.name}" for t in Base.metadata.sorted_tables
            if t.name in {"vouchers", "voucher_lines", "money_events", "money_lines", "periods",
                          "orders", "templates", "versions"} for c in t.columns]
    assert cols and not [c for c in cols if pattern.search(c)]
    assert pattern.search("money_events.account_no")


def test_l5_a_process_event_changes_no_view(db, staff):
    """L5: ein ``process.*``-Ereignis im Log ändert keine Ansicht des Geldes. Gegenprobe: eine
    Position ändert sie."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    before = beleg.view(db, order.object_id)
    log.event(db, "process.step_done", order.object_id, {"step": 1, "amount": "999.00"})
    assert beleg.view(db, order.object_id) == before
    beleg.add_line(db, order.object_id, line(price="1.00"))
    assert beleg.view(db, order.object_id) != before


# ---------------------------------------------------------------------------
# Mail: «Freigeben und senden», Vorschau ohne Nummer
# ---------------------------------------------------------------------------

def _channel(db, staff):
    from app.models import Mailbox
    channel = dc.company(sites.find_operator(db).object_id)
    if mailbox.usable(db, channel) is None:
        db.add(Mailbox(channel=channel, address=f"info+{channel}@example.ch",
                       owner_object_id=staff.object_id, token="x"))
        db.flush()
    return channel


def test_the_mail_releases_the_invoice_and_its_preview_draws_no_number(db, staff):
    """Die Vorschau der Mail zeigt die Rechnung, zieht aber keine Nummer und legt kein Dokument an;
    die Mail selbst stellt sie und trägt das Papier. Gegenprobe: nach dem Senden gibt es die Nummer."""
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    data = MessageIn(channel=_channel(db, staff), to=[order.party_object_id], subject="Rechnung",
                     body="Anbei die Rechnung.",
                     invoice={"order": order.object_id})
    seq = db.execute(text("SELECT last_value FROM object_id_seq")).scalar()
    html = communication.preview(db, data, staff)
    assert "Rechnung ansehen" in html
    assert db.execute(text("SELECT last_value FROM object_id_seq")).scalar() == seq
    assert not beleg.issued(db, beleg.voucher_of(db, order))
    msg = communication.create(db, data, staff)
    [event] = beleg.issued(db, beleg.voucher_of(db, order))
    paper = db.get(Document, event.document_id)
    link = db.query(MailLink).filter(MailLink.message_id == msg.id).one()
    assert paper.object_id in {d.object_id for d in mail_link.documents(db, link)}


def test_a_circular_carries_no_invoice(db, staff):
    order = make_order(db, staff)
    beleg.add_line(db, order.object_id, line())
    other = party(db, "Zweite")
    with pytest.raises(Invalid) as e:
        communication.create(db, MessageIn(
            channel=_channel(db, staff), to=[order.party_object_id, other.object_id],
            subject="Rechnung", body="x", delivery="circular",
            invoice={"order": order.object_id}), staff)
    assert e.value.field == "documents"


# ---------------------------------------------------------------------------
# Die Routen
# ---------------------------------------------------------------------------

@pytest.fixture
def as_who(db, monkeypatch):
    monkeypatch.setattr(db, "commit", db.flush)
    who = {}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: who["p"]

    def client(person):
        who["p"] = person
        act(db, "person", person.object_id, "test")
        return TestClient(app)
    yield client
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_current_user, None)


def test_the_routes(db, staff, as_who, make_person):
    order = make_order(db, staff)
    base = f"/api/v1/erp/orders/{order.object_id}"
    hall = make_person("employee")
    c = as_who(hall)
    r = c.post(base + "/lines", json={"kind": "service", "text": "Monteur", "quantity": "2",
                                      "price": "120.00"})
    assert r.status_code == 200, r.text
    lid = r.json()["lines"][0]["id"]
    r = c.patch(f"{base}/lines/{lid}", json={"price": "0"})
    assert r.status_code == 200 and r.json()["may_issue"] is False
    r = as_who(staff).post(base + "/invoice", json={})
    assert r.status_code == 400 and r.json()["code"] == "gate_T7", r.text
    c = as_who(hall)
    # G9 (Inhaber 22.12.2026): Positionen und Vorschau für jedes Personal, gestellt mit «Büro» oder als Admin.
    r = c.patch(f"{base}/lines/{lid}", json={"zero_reason": "kulanz"})
    assert r.json()["may_issue"] is False and "«Büro»" in r.json()["why"]
    assert c.post(base + "/invoice", json={}).status_code == 403
    c = as_who(make_person("employee", competences=[comp.BUERO]))
    r = c.post(base + "/invoice/preview", json={})
    assert r.status_code == 200 and r.json()["number"] is None
    r = c.post(base + "/invoice", json={"service_from": str(clock.today())})
    assert r.status_code == 200, r.text
    assert re.fullmatch(r"\d{9}", r.json()["number"])
    assert c.delete(f"{base}/lines/{lid}").status_code == 409
    company = order.company_object_id
    r = c.post(f"/api/v1/erp/companies/{company}/periods", json={"until": "2026-11-30"})
    assert r.status_code == 403
    r = as_who(staff).post(f"/api/v1/erp/companies/{company}/periods", json={"until": "2026-11-30"})
    assert r.status_code == 200 and r.json()["closed_until"] == "2026-11-30"


def test_a_period_closes_at_most_to_the_end_of_this_month():
    """Ein Tippfehler («2036») sperrt die Bücher nicht für Jahre: höchstens bis Ende des laufenden
    Monats. Gegenprobe: das Monatsende selbst geht."""
    from datetime import date

    from app.services import periods

    today = date(2026, 12, 19)
    assert "laufenden Monats" in periods.close_problem(None, date(2036, 12, 31), today)
    assert periods.close_problem(None, date(2026, 12, 31), today) is None
