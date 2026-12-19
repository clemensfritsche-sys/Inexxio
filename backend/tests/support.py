"""Gemeinsame Hilfen der Wächter — bewusst winzig, bewusst ohne eigene Regel.

Was hier steht, ist **Bedienung**, keine Fachaussage: die Tests sollen die echten
Dienstpfade rufen, nicht deren Regeln nachbauen.
"""

def after_save(db) -> None:
    """**Die Handlung ist gespeichert** – was danach hinausgeht (``core/outside.after``), geht
    jetzt, in dieser zurückrollbaren Sitzung. Der Versand läuft im Betrieb in eigener Sitzung
    über ``send_due`` (``mailbox.send_after``); hier geht jede wartende Mail über dieselbe
    Stelle ``mailbox.send`` – auch mit einem nachgebildeten Postfach."""
    from app.models import Message
    from app.services import mailbox
    db.flush()
    for _, fn in db.info.pop("outside_after", []):
        if fn is not mailbox._send_due_alone:
            fn()
            continue
        for msg in db.query(Message).filter(Message.outgoing.is_(True),
                                            Message.is_active.is_(True)).order_by(Message.id):
            mailbox.send(db, msg)
