"""Was die KI kann, sagen die Routen und ihre Felder – nicht ihr Auftrag (Inhaber 08.12.2026).

Der Auftrag (``assets/ai/auftrag.md``, ``talk.FORMAT``, ``follow.FOLLOW_FORMAT``) beschreibt nur, wie
sie arbeitet. Nennt er eine Route, steht dort eine Regel, die nur die KI kennt – Claude über MCP
sähe sie nie, ein Mensch auch nicht. Sie gehört an das Feld der Route."""

import re

from app.services import follow, talk

ROUTE = re.compile(r"/api/v1/|\b(GET|POST|PATCH|PUT|DELETE) /")


def _texts() -> dict[str, str]:
    return {"auftrag.md": talk.AUFTRAG, "talk.FORMAT": talk.FORMAT,
            "follow.FOLLOW_FORMAT": follow.FOLLOW_FORMAT}


def test_the_brief_names_no_route():
    bad = {name: ROUTE.search(t).group(0) for name, t in _texts().items() if ROUTE.search(t)}
    assert not bad, f"Der Auftrag nennt eine Route – die Regel gehört ans Feld: {bad}"


def test_the_guard_catches_a_route():
    # Gegenprobe: die frühere Notiz-Regel im Auftrag wäre aufgefallen.
    assert ROUTE.search('Handlung «POST /api/v1/erp/messages» mit `channel` "note"')
