"""►►► **Eine Anfrage hat eine Grösse** (``core/body_limit``) – gezählt beim Empfangen, 413 in der Hausform. ◄◄◄"""

import pytest
from fastapi.testclient import TestClient

from app.core import body_limit
from app.core.body_limit import DEFAULT, FILES, MB
from app.main import app
from app.services import attachments

client = TestClient(app, raise_server_exceptions=False)
LARGER = body_limit.limits(app.routes)


def _pieces(size: int):
    """Ein Rumpf ohne angekündigte Länge."""
    for _ in range(size // 65_536 + 1):
        yield b" " * 65_536


def _limit(method: str, path: str) -> int:
    return next((n for p, m, n in LARGER if method in m and p.match(path)), DEFAULT)


@pytest.mark.parametrize("path", ["/api/v1/auth/link", "/api/v1/erp/orders", "/api/v1/mcp", "/api/v1/public/page",
                                  "/api/v1/payments/webhook"])
def test_a_large_request_ends_with_413_whoever_sends_it(path):
    for body in (_pieces(DEFAULT), b"[" * (DEFAULT + 1)):
        res = client.post(path, content=body, headers={"Content-Type": "application/json"})
        assert res.status_code == 413 and res.json() == {
            "detail": "Die Anfrage ist zu gross – höchstens 3 MB.", "code": "too_large"}


def test_it_stops_receiving_at_the_limit():
    """Gelesen wird nur bis zur Grenze – der Rest kommt nie in den Speicher."""
    read = 0

    def body():
        nonlocal read
        for part in _pieces(60 * MB):
            read += len(part)
            yield part
    import asyncio
    parts, sent = body(), []

    async def receive():
        return {"type": "http.request", "body": next(parts), "more_body": True}

    async def send(message):
        sent.append(message)
    asyncio.run(app({"type": "http", "method": "POST", "path": "/api/v1/auth/link", "query_string": b"", "headers": [
        (b"content-type", b"application/json")], "client": ("192.0.2.1", 1), "server": ("x", 80), "scheme": "http",
        "http_version": "1.1", "root_path": ""}, receive, send))
    assert read <= DEFAULT + 65_536
    assert [m["status"] for m in sent if m["type"] == "http.response.start"] == [413]


def test_every_route_with_a_file_takes_a_file():
    """Aus den Routen gelesen: jede Route mit einem Datei-Feld im Schema nimmt eine Datei an – keine Liste von Hand."""
    paths = [(m.upper(), p) for p, ops in app.openapi()["paths"].items() for m, op in ops.items()
             if "multipart/form-data" in (op.get("requestBody") or {}).get("content", {})]
    assert len(paths) >= 8
    assert all(_limit(m, p) == FILES for m, p in paths), paths
    assert attachments.MAX_FILE_BYTES < FILES
    assert _limit("PUT", "/api/v1/mcp/upload/abc") == FILES
    assert DEFAULT < _limit("POST", "/api/v1/contact") < FILES
    assert _limit("POST", "/api/v1/erp/orders") == _limit("GET", "/api/v1/contact") == DEFAULT


def test_a_file_passes_where_files_belong():
    """Mehr als ``DEFAULT``, weniger als ``FILES``: die Route antwortet selbst (hier: nicht angemeldet)."""
    res = client.post("/api/v1/erp/documents/read", files={"files": ("a.pdf", b"x" * (DEFAULT + MB))})
    assert res.status_code in (401, 403)
    assert client.post("/api/v1/erp/documents/read",
                       files={"files": ("a.pdf", b"x" * (FILES + 1))}).status_code == 413


def test_the_largest_real_request_fits():
    """Das längste Feld jedes Schemas ganz ausgeschöpft, jedes Zeichen maskiert (6 Bytes): bleibt unter ``DEFAULT``."""
    def longest(node) -> int:
        kids = node.values() if isinstance(node, dict) else node if isinstance(node, list) else ()
        own = node.get("maxLength", 0) if isinstance(node, dict) and node.get("type") == "string" else 0
        return max([own, *map(longest, kids)])
    schemas = app.openapi()["components"]["schemas"]
    assert longest(schemas) == 600_000, "die Unterschrift (Base64, ein Byte je Zeichen)"
    texts = {k: v for k, v in schemas.items() if longest(v) < 600_000}
    assert longest(texts) * 6 < DEFAULT and 600_000 < DEFAULT


def test_the_schema_is_not_public():
    assert client.get("/openapi.json").status_code == 404
    assert app.openapi()["paths"]
