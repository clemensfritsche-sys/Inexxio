"""**Befund 3** (``docs/konzept/neubau/bestandsaufnahme-code.md`` §5): die Aufgabe
«Ausfuhrnachweis fehlt» verschwindet still nach 120 Tagen.

Ein Export ist gestellt und bezahlt, der Ausfuhrnachweis fehlt – die Leiste sagt «wir sind dran»
(``voucher_view.lage`` → ``ours``), also ist es eine Aufgabe. Ändert sich am Beleg 120 Tage nichts
und kommt keine Geld-Zeile, lässt der Vorfilter ``tasks._PAYMENT_CANDIDATES`` ihn weg – die
Aufgabe ist fort, obwohl der Nachweis weiter fehlt (MWST-Risiko: 0 % Export ohne Nachweis).

Belegt: der Test schlägt heute fehl (erwarteter Fehler). Den alten Code ändert E0 nicht; E5 behebt.
"""

from datetime import timedelta

import pytest
from sqlalchemy import text

from tests.scenes import voucher as scene


def _export_billed_and_paid(db):
    """Ware nach Deutschland, angeboten, angenommen, AB freigegeben, Rechnung, voll bezahlt."""
    scene.house(db)
    who = scene.party(db, country="DE")
    cfg = {"direction": "in", "parties": [{"party": who.object_id, "ref": "Art. 1"}],
           "ownership": "party"}
    art = scene.article(db, steps=[{"module_type": "beleg", "config": cfg}], capture=False)
    order, steps = scene.release(db, art, quantity=3)
    step = next(s for s in steps if s.module_type == "beleg")
    from app.services import voucher as svc, voucher_head
    row = svc.of_step(db, step.id)
    lines = voucher_head.lines_of(db, row)
    scene.do(db, order, step, "price",
             lines=[{"article_id": ln.article_id, "price": "320.00"} for ln in lines])
    scene.do(db, order, step, "incoterm", incoterm="DAP")
    scene.do(db, order, step, "terms", payment_days=30, lead_days=5)
    scene.do(db, order, step, "ask")
    scene.do(db, order, step, "agree", party=who.object_id)
    scene.do(db, order, step, "release", kind="confirmation")
    scene.do(db, order, step, "bill")
    scene.do(db, order, step, "pay", amount=str(row.amount), method="transfer")
    return order, step, row


def _age(db, row, days):
    """Am Beleg geschieht ``days`` Tage lang nichts: keine Änderung, keine Geld-Zeile."""
    from app.core import clock
    old = clock.utcnow() - timedelta(days=days)
    for table, column, where in (("vouchers", "updated_at", "id"),
                                 ("voucher_entries", "created_at", "voucher_id")):
        db.execute(text(f"ALTER TABLE {table} DISABLE TRIGGER USER"))
        db.execute(text(f"UPDATE {table} SET {column} = :t WHERE {where} = :id"),
                   {"t": old, "id": row.id})
        db.execute(text(f"ALTER TABLE {table} ENABLE TRIGGER USER"))
    db.expire_all()


def _still_ours(db, order, step, row):
    """Der Nachweis fehlt, und die Leiste sagt «wir sind dran» – die Regel will eine Aufgabe."""
    from app.services import voucher_head
    from app.services.voucher_view import lage
    state = lage(db, row, order=order, step=step)
    return voucher_head.proof_missing(db, row) and state["key"] == "proof" and state.get("ours")


def test_the_scene_is_a_missing_export_proof_and_a_task(db):
    """Vorbedingung (muss grün sein, sonst belegt der erwartete Fehler unten nichts)."""
    from app.services import tasks
    order, step, row = _export_billed_and_paid(db)
    assert _still_ours(db, order, step, row)
    assert f"pay:{row.id}" in {t.key for t in tasks.collect(db)}
    _age(db, row, 119)
    assert f"pay:{row.id}" in {t.key for t in tasks.collect(db)}, "Bis 120 Tage steht sie da."


@pytest.mark.xfail(strict=True, reason="Befund 3, behebt E5")
def test_the_export_proof_task_never_disappears_silently(db):
    from app.services import tasks
    order, step, row = _export_billed_and_paid(db)
    _age(db, row, 121)
    assert _still_ours(db, order, step, row), "Vorbedingung"
    assert f"pay:{row.id}" in {t.key for t in tasks.collect(db)}, (
        "Die Aufgabe «Ausfuhrnachweis» ist nach 120 Tagen still verschwunden (Befund 3).")
