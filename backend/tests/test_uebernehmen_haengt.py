"""►►► **«Übernehmen» steht nicht still** (Befund vom 26.12.2026: rund 30 Sekunden, nachgestellt). ◄◄◄

Bug-Formen: (a) weniger Threads als zugelassene Anfragen – die einen halten jede Verbindung und warten auf einen Thread, die
anderen halten jeden Thread und warten auf eine Verbindung; (b) ein Klick hält zwei Verbindungen; (c) der Dienst liest einen
Bauplan, der nicht der des Codes ist.
"""

import asyncio
import json
import re
from pathlib import Path

from anyio import to_thread

from app import main
from app.core.actor import act
from app.services import handgriff
from tests import factories
from tests.runner import session

DEPLOY = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "deploy.yml"


def test_every_admitted_request_gets_a_thread(monkeypatch):
    monkeypatch.setattr(main, "_startup", lambda: None)
    admitted = int(re.search(r"--concurrency (\d+)", DEPLOY.read_text(encoding="utf-8")).group(1))

    async def threads() -> float:
        async with main.lifespan(main.app):
            return to_thread.current_default_thread_limiter().total_tokens
    assert asyncio.run(threads()) > admitted, "(a)"


def test_the_request_holds_no_connection_while_the_action_runs(monkeypatch):
    db = session()
    try:
        staff = factories.new_person(db, "employee")
        db.commit()
        act(db, "person", staff.object_id)
        hid, out = handgriff.prepare(
            db, staff, method="POST", path="/api/v1/erp/messages", line="Notiz", home=staff.object_id, mcp=1,
            body={"channel": "note", "about": [staff.object_id], "subject": "Kran 3", "body": "quietscht"})
        assert hid, out.detail
        db.commit()
        held, real = [], handgriff.call

        def call(*a, **k):
            held.append(db.in_transaction())
            return real(*a, **k)
        monkeypatch.setattr(handgriff, "call", call)
        _h, out = handgriff.run(db, staff, hid)
        assert out.ok, out.detail
        assert held == [False], "(b)"
    finally:
        db.close()


def test_the_service_reads_the_plan_of_the_code(monkeypatch):
    computed = json.loads(json.dumps(main.app.openapi()))
    monkeypatch.setenv("K_SERVICE", "inexxio-backend")
    monkeypatch.setattr(main.app, "openapi", lambda: 1 / 0)
    assert handgriff._spec(main.app) == computed, "(c)"
