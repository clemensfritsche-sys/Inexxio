"""►► **Der Zustand eines Auftrags** (``services/order_status``). ◄◄ Bug-Formen: ein stornierter Auftrag hiess
«Abgeschlossen»; ein fertiger, nie verrechneter ebenso; in der Liste stand gar keiner."""

from sqlalchemy import event

from app.core.auth import require_employee
from app.domain import order_states as st
from app.main import app
from app.schemas.money import CancelIn, ServiceIn
from app.services import money as beleg
from app.services import ai_tools, credits, invoices, order_status, planning, steps
from tests.test_geld import line, make_order
from tests.test_offerte_schluss import _pay, _voucher, as_who, db, staff  # noqa: F401

STEP = {"what": "Schweissen", "text": "", "who": ["weld"], "where": "", "when": "always"}


def _order(db, staff, billing="at_end", *lines):  # noqa: F811
    order = make_order(db, staff, content={"start": {"pieces": "none"}, "billing": billing, "steps": [dict(STEP)]})
    for ln in lines:
        beleg.add_line(db, order.object_id, ln)
    return order


def _done(db, staff, order):  # noqa: F811
    steps.done(db, staff, order, 1, None, scanned=False)


def _state(db, order):  # noqa: F811
    return order_status.of(db, [order])[order.id]


def test_from_running_to_closed(db, staff):  # noqa: F811
    order = _order(db, staff, "at_end", line(quantity="1", price="320.00"))
    assert _state(db, order) is None and not planning.closed(db, order)
    _done(db, staff, order)
    assert _state(db, order) == st.RECHNUNG_OFFEN and planning.closed(db, order)
    invoices.release(db, staff, order.object_id, ServiceIn())
    assert _state(db, order) == st.ZAHLUNG_OFFEN
    _pay(db, staff, _voucher(db, order), "345.92")
    assert _state(db, order) == st.ABGESCHLOSSEN


def test_nothing_to_bill_is_simply_closed(db, staff):  # noqa: F811
    """«Keine Rechnung» und alles gratis: «Abgeschlossen». Gegenprobe: ohne eine Position ist noch nichts erfasst."""
    for want, order in ((st.ABGESCHLOSSEN, _order(db, staff, "none")),
                        (st.ABGESCHLOSSEN, _order(db, staff, "at_end", line(price="0", zero_reason="garantie"))),
                        (st.RECHNUNG_OFFEN, _order(db, staff, "at_end"))):
        assert _state(db, order) is None
        _done(db, staff, order)
        assert _state(db, order) == want


def test_cancelled_is_never_closed(db, staff):  # noqa: F811
    order = _order(db, staff, "at_end", line(quantity="1", price="320.00"))
    credits.cancel(db, staff, order.object_id, CancelIn(reason="Irrtum"))
    assert _state(db, order) == st.STORNIERT and planning.closed(db, order)


def test_the_record_the_list_the_search_and_the_ai_say_the_same(db, staff, as_who):  # noqa: F811
    order = _order(db, staff, "at_end", line(quantity="1", price="320.00"))
    _done(db, staff, order)
    app.dependency_overrides[require_employee] = lambda: staff
    try:
        http = as_who(staff)
        nr = order.object_id
        one = http.get(f"/api/v1/erp/orders/{nr}").json()["state"]
        [row] = http.get("/api/v1/erp/orders", params={"q": str(nr)}).json()
    finally:
        app.dependency_overrides.pop(require_employee, None)
    assert one == row["state"] == st.RECHNUNG_OFFEN
    assert f'"state":"{st.RECHNUNG_OFFEN}"' in ai_tools.record(db, staff, nr)


def test_a_list_asks_a_fixed_number_of_questions(db, staff):  # noqa: F811
    """Bug-Form: je Auftrag ein Bündel Abfragen – der Feed lüde mit jedem Auftrag langsamer."""
    orders = [_order(db, staff, "none") for _ in range(6)]
    count = [0]
    listen = lambda *a: count.__setitem__(0, count[0] + 1)  # noqa: E731
    engine = db.get_bind()
    seen = []
    event.listen(engine, "before_cursor_execute", listen)
    try:
        for n in (2, 6):
            count[0] = 0
            order_status.of(db, orders[:n])
            seen.append(count[0])
    finally:
        event.remove(engine, "before_cursor_execute", listen)
    assert seen[1] <= seen[0], seen


def test_orders_and_templates_page_like_the_documents(db, staff, as_who):  # noqa: F811
    """Seite um Seite kommt jeder genau einmal, der jüngste zuerst. Bug-Form: höchstens 200, der Rest fehlte still."""
    made = [_order(db, staff, "none").object_id for _ in range(5)]
    app.dependency_overrides[require_employee] = lambda: staff
    try:
        http = as_who(staff)
        for path in ("orders", "templates"):
            pages = [[r["object_id"] for r in http.get(f"/api/v1/erp/{path}", params={"limit": 2, "offset": at}).json()]
                     for at in (0, 2)]
            seen = pages[0] + pages[1]
            assert len(set(seen)) == 4, path
            if path == "orders":
                assert seen == made[::-1][:4]
            assert http.get(f"/api/v1/erp/{path}", params={"limit": 201}).status_code == 422
    finally:
        app.dependency_overrides.pop(require_employee, None)
