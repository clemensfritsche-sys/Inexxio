import logging
import re
import time
import traceback
from contextlib import asynccontextmanager

from anyio import to_thread
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import HTTPConnection
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError

from .core.config import get_settings
from .domain.errors import Invalid, Rejected, rejected
from .core import locks, outside
from .core.body_limit import BodyLimit
from .core.actor import system_session
from .core.database import Base
from .domain import log as log_domain
from .routers import (
    access, admin, articles, assistant, attachments, auth, communication, contact, device, dictation, documents, erp, feed, legal,
    health, history, internal, mail_rest, website,
    bank, conformity, expenses, ledger, logins, mcp, money, newsletter, onshape, orders, passkey, pay, payments, pieces, planning, recalls, vat, steps, finish, loops, year,
    public_documents, sales, shop, site_stats, spam, tasks, templates, timekeeping,
)
from .core import report

settings = get_settings()

# Auch was Bibliotheken über ``logging`` melden, geht durch die eine Meldestelle (``core/report``).
logging.basicConfig(level=logging.INFO, handlers=[report.Handler()], force=True)


def _log_secrets() -> dict[str, list[str]]:
    """Jede Tabelle des Modells → die Spalten, die nie im Klartext ins Log gehen: Geheimes
    (``domain/log.SECRET_COLUMNS``, je Tabelle ``SECRET_BY_TABLE``) und Binäres (Dateien,
    Schlüssel)."""
    from sqlalchemy import LargeBinary

    import app.models  # noqa: F401 – füllt die Metadaten
    return {name: sorted(c.name for c in table.columns
                         if c.name in log_domain.SECRET_COLUMNS
                         or c.name in log_domain.SECRET_BY_TABLE.get(name, ())
                         or isinstance(c.type, LargeBinary))
            for name, table in Base.metadata.tables.items()}


def _sync_database_rules(db) -> None:
    """**Zeiteinträge sind append-only, und jede Änderung steht im Log – das steht in der
    Datenbank.** Die Trigger folgen bei jedem Start aus der Fachschicht
    (``log.append_only_sql`` · ``log.triggers_sql``) – geschrieben wird nur, wer nicht genau so dasteht: kommt eine neue Tabelle ins Modell, gilt
    es ab dem nächsten Start auch unten, ohne dass jemand an eine Migration denken muss. Scheitert das (auch: eine Tabelle, von der das Log nicht weiss, an welchem
    Ding sie hängt), startet der Dienst nicht."""
    db.execute(text(log_domain.append_only_sql()))
    db.execute(text(log_domain.triggers_sql(_log_secrets())))


def _seed(name: str, fn) -> None:
    """Ein Start-Schritt mit Daten (nicht Schema) in eigener Sitzung: scheitert er, steht
    es im Log, und der Dienst läuft – die Daten fehlen dann, sichtbar, statt alles
    anzuhalten."""
    db = system_session("start")
    try:
        fn(db)
        db.commit()
    except Exception as e:
        db.rollback()
        report.warn(f"Start-Schritt «{name}» fehlgeschlagen: {e!r}")
    finally:
        db.close()


def _adopt_documents(db) -> None:
    """Die Rechtstexte werden einmal Dokumente (``legal.adopt_templates``) – selbstbegrenzend."""
    from .services import legal
    done = legal.adopt_templates(db)
    if done:
        report.info(f"Rechtstexte als Dokumente übernommen: {done}")


def _ensure_operator(db) -> None:
    """Der Betreiber (``sites.operator``) ist ein nummerierter Datensatz – beim Start
    einmal angelegt, unabhängig davon, ob jemand die Einstellungen öffnet."""
    from .services.sites import operator
    operator(db)


def _seal(db) -> None:
    """Abgeschlossene Tage des Logs versiegeln (``services/log.seal_due``)."""
    from .services import log
    done = log.seal_due(db)
    if done:
        report.info(f"Log versiegelt: {done} Tag(e)")


#: So oft versucht der Start, die Regeln zu schreiben, und so viele Sekunden dazwischen (zusammen rund 40 Sekunden –
#: Cloud Run gibt einem Start vier Minuten).
RULES_TRIES, RULES_PAUSE = 15, 2.0


def _write_rules() -> None:
    """Die Regeln der Datenbank in einer Transaktion: ganz oder gar nicht."""
    db = system_session("start")
    try:
        # einmal zur Zeit je Datenbank: Worker und Instanzen warten aufeinander
        locks.xact(db, locks.STARTUP)
        locks.brief(db)
        _sync_database_rules(db)
        db.commit()
    finally:
        db.close()


def _rules() -> None:
    """►► **Der Start hält das laufende ERP nie auf.** ◄◄ Ist ein Trigger zu schreiben und braucht jemand die Tabelle gerade
    (die KI antwortet in einem Gespräch), gibt er nach kurzer Zeit nach (``locks.BRIEF``) und versucht es wieder. Wird sie
    nicht frei, startet der Dienst nicht – die bisherige Revision läuft weiter."""
    for left in reversed(range(RULES_TRIES)):
        try:
            return _write_rules()
        except OperationalError as exc:
            if not left or not locks.gave_way(exc):
                raise
            report.info("Start: eine Tabelle ist gerade gesperrt – neuer Versuch", left=left)
            time.sleep(RULES_PAUSE)


def _startup() -> None:
    """Was aus dem Code folgt – das Schema baut allein die Migration (``start.sh``)."""
    _rules()
    _seed("Betreiber", _ensure_operator)
    _seed("Rechtstexte", _adopt_documents)
    _seed("Siegel des Logs", _seal)
    _check_geoip()


def _check_geoip() -> None:
    """Ohne IP→Land-Tabelle kennt der Dienst kein Land (Kontaktdaten, Statistik) – das darf nie
    still geschehen (bis November 2026 fehlte sie unbemerkt): eine Meldung der Stufe ERROR."""
    from .services import geoip
    if not geoip.ready():
        report.error("GEOIP table missing – the visitor's country stays unknown (backend/scripts/build_geoip.py)")


#: ►► **Jede zugelassene Anfrage bekommt einen Thread** ◄◄ – mehr, als Cloud Run zugleich schickt (``--concurrency 80``). Mit
#: den üblichen 40 hielten zehn Anfragen alle Verbindungen und warteten auf einen Thread, während 40 in ihren Threads auf eine
#: Verbindung warteten: 30 Sekunden Stillstand (26.12.2026).
THREADS = 100


@asynccontextmanager
async def lifespan(app: FastAPI):
    _startup()      # vor der ersten Anfrage: blockieren darf es hier
    to_thread.current_default_thread_limiter().total_tokens = THREADS
    yield


def _null_path(value, path: str = "") -> str | None:
    """Der Pfad des ersten Texts mit einem Nullzeichen («lines.0.text») – oder ``None``."""
    if isinstance(value, str):
        return path if "\x00" in value else None
    pairs = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    return next((found for k, v in pairs
                 if (found := _null_path(v, f"{path}.{k}" if path else str(k))) is not None), None)


async def no_null_characters(conn: HTTPConnection) -> None:
    """►► **Ein Nullzeichen im Text ist eine Abweisung mit ihrem Feld** – die Datenbank kann es nicht speichern
    (sonst 500). Eine Stelle für jede Route mit JSON; es kommt nur beim Kopieren aus fremden Dateien vor. ◄◄"""
    if not isinstance(conn, Request) or "json" not in conn.headers.get("content-type", ""):
        return
    if b"\\u0000" not in await conn.body():
        return
    try:
        path = _null_path(await conn.json())
    except ValueError:
        return                                      # kein gültiges JSON – das weist die Prüfung der Eingabe ab
    if path is not None:
        raise Invalid("Dieser Text enthält ein unsichtbares Zeichen, das sich nicht speichern lässt – tippe ihn neu.",
                      field=path or None)


app = FastAPI(
    dependencies=[Depends(no_null_characters)],
    title=settings.app_name,
    version=settings.app_version,
    # Der Bauplan der Schnittstelle ist nicht öffentlich – MCP, Export und Tests lesen ``app.openapi()``.
    openapi_url="/openapi.json" if settings.debug else None,
    docs_url="/api/docs" if settings.debug else None,
    redoc_url="/api/redoc" if settings.debug else None,
    lifespan=lifespan,
)

app.add_middleware(BodyLimit, routes=lambda: app.routes)      # zuinnerst: auch das 413 trägt CORS
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Rejected)
async def rejected_handler(request: Request, exc: Rejected):
    """►►► **Jede Abweisung, EINE Form** (``domain/errors``): ``{detail, code, field?}`` mit dem
    Status ihrer Art. ◄◄◄"""
    return JSONResponse(status_code=exc.status, content=exc.body())


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    """Was der Rahmen selbst abweist (unbekannter Pfad, falsche Methode, fehlender Token) – in
    derselben Form wie jede Abweisung."""
    kind = rejected(exc.status_code, "")
    detail = {404: "Diese Adresse gibt es nicht.", 405: "Diese Methode gibt es hier nicht.",
              401: "Nicht angemeldet.", 403: "Nicht angemeldet."}.get(exc.status_code, str(exc.detail))
    return JSONResponse(status_code=exc.status_code, headers=getattr(exc, "headers", None),
                        content={"detail": detail, "code": kind.code})


@app.exception_handler(outside.NeedsHand)
async def needs_hand_handler(request: Request, exc: outside.NeedsHand):
    """Im Probelauf eines Handgriffs: diese Handlung geht nach aussen oder speichert
    zwischendurch – sie braucht die Person selbst (``core/outside``)."""
    return JSONResponse(status_code=409, content={
        "detail": f"Das geht nur von Hand ({exc.what}).", "code": "hand", "hand": exc.what})


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    """Ein verletzter DB-Constraint ist ein **Eingabe**-Fehler: 400 mit einem Satz, der die
    betroffene **Spalte** nennt – der Zeileninhalt gehört ins Log, nie in die Oberfläche."""
    tb = traceback.format_exc()
    report.error(f"IntegrityError on {request.method} {request.url.path}\n{tb}")
    raw = str(getattr(exc, "orig", exc))
    column = None
    match = re.search(r'column "([^"]+)"', raw)
    if match:
        column = match.group(1)
    if "not-null" in raw or "NotNullViolation" in raw:
        detail = (f"Pflichtangabe «{column}» fehlt." if column
                  else "Eine Pflichtangabe fehlt.")
    elif "unique" in raw.lower():
        # **Welche Angabe** doppelt ist, sagt Postgres in «Key (…)» – genannt wird die Spalte,
        # nie ihr Inhalt (T3 Nr. 25: «Dieser Wert ist bereits vergeben» sagte nicht, welcher).
        key = re.search(r"Key \((.+?)\)=", raw)
        column = column or (key.group(1) if key else None)
        detail = (f"«{column}» ist bereits vergeben." if column
                  else "Dieser Wert ist bereits vergeben.")
    else:
        detail = "Die Angaben verletzen eine Datenbank-Regel und wurden nicht gespeichert."
    return JSONResponse(status_code=400, content={"detail": detail, "code": "invalid"})


#: Rohe Pydantic-Meldungen → Klartext. Was hier nicht steht, wird als Regel-Satz
#: durchgereicht, mit dem Feldnamen davor.
_VALIDATION_TEXTS: tuple[tuple[str, str], ...] = (
    ("Field required", "fehlt"),
    ("at least 1 character", "darf nicht leer sein"),
    ("at least", "ist zu kurz"),
    ("at most", "ist zu lang"),
    ("valid integer", "muss eine ganze Zahl sein"),
    ("valid number", "muss eine Zahl sein"),
    ("valid boolean", "muss ja oder nein sein"),
    ("greater than or equal", "ist zu klein"),
    ("less than or equal", "ist zu gross"),
    ("valid list", "muss eine Liste sein"),
    ("valid dictionary", "hat die falsche Form"),
    ("Extra inputs are not permitted", "gibt es hier nicht"),
)

#: Feldnamen → das Wort, das der Mensch auf dem Bildschirm sieht. Ein Feld, das hier
#: fehlt, erscheint mit seinem technischen Namen – unschön, aber ehrlich, und es fällt
#: auf. Eine erfundene Übersetzung wäre schlimmer.
_FIELD_LABELS: dict[str, str] = {
    "name": "Name",
    "label": "Bezeichnung",
    "type": "Typ",
}


def _sentence(text: str) -> str:
    """Ein Satz endet mit einem Punkt – so reihen sich mehrere Abweisungen als Sätze aneinander."""
    return text if text.endswith((".", "?", "!")) else f"{text}."


def _field_path(loc: tuple) -> str:
    """``('body', 'steps', 0, 'name')`` → «Prozessschrittmodule → 1 → Name» – **wo** der
    Fehler steckt; Listen-Indizes ab 1."""
    parts: list[str] = []
    for item in loc:
        if item in ("body", "query", "path"):
            continue
        if isinstance(item, int):
            parts.append(str(item + 1))
        else:
            parts.append(_FIELD_LABELS.get(str(item), str(item)))
    return " → ".join(parts)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Eingabefehler in **Klartext**: was fehlt, und wo – an einer Stelle für jeden
    Endpunkt. Ins Log kommen nur Ort und Art der Fehler, nie die Eingabe selbst (sie kann
    Personendaten tragen)."""
    seen: list[str] = []
    # **Jede Abweisung nennt ihr Feld** – je Feld der erste Satz, damit die Oberfläche ihn an
    # das Feld schreibt und die KI weiss, welchen Wert sie korrigieren muss.
    fields: dict[str, str] = {}
    for err in exc.errors():
        # Das **genaue Feld**: der Pfad im Rumpf, Listen mit ihrem Index ab 0 – «rates.qst.0.
        # debtor_number» –, dazu das Feld oben («rates»), wie es eine Maske ohne Unterfelder
        # liest. Eine Liste allein am Anfang (Rumpf als Liste) und die Zweige einer Union
        # («function-after[…]») nennen kein Feld.
        steps = [str(x) for x in (err.get("loc") or ()) if x not in ("body", "query", "path")
                 and not re.search(r"[^\w]", str(x))]
        while steps and steps[0].isdigit():
            steps.pop(0)
        top = next((x for x in steps if not x.isdigit()), "")
        key = ".".join(steps)
        where = _field_path(tuple(err.get("loc") or ()))
        # ``Value error, …`` ist Pydantic-Rahmen um eine **selbst geschriebene** Meldung
        # aus einem Feld-Validator. Die ist bereits Klartext – sie braucht die Übersetzung
        # nicht, nur den Rahmen weg.
        raw = str(err.get("msg") or "").removeprefix("Value error, ")
        what = next((text for needle, text in _VALIDATION_TEXTS if needle in raw), raw)
        # Nennt die Meldung ihr Feld schon selbst, wäre der Pfad davor ein Stottern
        # («Name: Name ist ein Pflichtfeld»).
        head = where.split(" → ")[-1] if where else ""
        line = what if (head and head.lower() in what.lower()) else (
            f"{where}: {what}" if where else what)
        if line not in seen:
            seen.append(line)
        for name in dict.fromkeys((key, top)):
            if name and name not in fields:
                fields[name] = what
    shape = [(list(e.get("loc") or ()), e.get("type")) for e in exc.errors()]
    report.warn(f"422 on {request.method} {request.url.path} – {shape}")
    # **Ein Feld, das es nicht gibt, ist kein fehlender Wert** (``extra="forbid"``): eigener Code –
    # die KI macht daraus keinen Vorschlag, der Entwurf liesse es still fallen (``handgriff``).
    code = "unknown_field" if any(t == "extra_forbidden" for _loc, t in shape) else "invalid"
    return JSONResponse(
        status_code=422,
        content={"detail": " ".join(_sentence(s) for s in seen) or "Die Eingaben sind unvollständig.",
                 "code": code, **({"field": next(iter(fields)), "fields": fields}
                                       if fields else {})},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Letzte Auffanglinie: Traceback ins Log, eine **JSON-Antwort** an den Client
    (ausserhalb der Produktion mit der Ursache in ``detail``)."""
    tb = traceback.format_exc()
    report.error(f"Unhandled exception on {request.method} {request.url.path}\n{tb}")
    expose = settings.debug or settings.app_env.lower() != "production"
    detail = f"{type(exc).__name__}: {exc}" if expose else "Interner Serverfehler"
    return JSONResponse(status_code=500, content={"detail": detail, "code": "failed"})

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(passkey.router)
app.include_router(contact.router)
app.include_router(website.router)
app.include_router(admin.router)
app.include_router(erp.router)
app.include_router(access.router)
app.include_router(attachments.router)
app.include_router(documents.router)
app.include_router(onshape.router)
app.include_router(public_documents.router)
app.include_router(payments.router)
app.include_router(legal.router)
app.include_router(mail_rest.router)
app.include_router(communication.router)
app.include_router(communication.callback_router)
app.include_router(history.router)
app.include_router(newsletter.router)
app.include_router(newsletter.me_router)
app.include_router(newsletter.erp_router)
app.include_router(timekeeping.router)
app.include_router(pay.router)
app.include_router(pay.me_router)
app.include_router(pay.me_pay_router)
app.include_router(tasks.router)
app.include_router(spam.router)
app.include_router(assistant.router)
app.include_router(dictation.router)
app.include_router(internal.router)
app.include_router(mcp.router)
app.include_router(site_stats.router)
app.include_router(templates.router)
app.include_router(articles.router)
app.include_router(sales.router)
app.include_router(sales.public_router)
app.include_router(shop.router)
app.include_router(shop.public_router)
app.include_router(device.router)
app.include_router(feed.router)
app.include_router(pieces.router)
app.include_router(steps.router)
app.include_router(planning.router)
app.include_router(conformity.router)
app.include_router(vat.router)
app.include_router(bank.router)
app.include_router(ledger.router)
app.include_router(year.router)
app.include_router(loops.router)
app.include_router(finish.router)
app.include_router(recalls.router)
app.include_router(logins.router)
app.include_router(orders.router)
app.include_router(expenses.router)          # vor «money»: …/money/bills ist keine Art einer Rechnung
app.include_router(money.router)


@app.get("/")
def root():
    """Name und Version – ``docs`` nur, wenn die Dokumentation eingeschaltet ist."""
    out = {"name": settings.app_name, "version": settings.app_version}
    if app.docs_url:
        out["docs"] = app.docs_url
    return out
