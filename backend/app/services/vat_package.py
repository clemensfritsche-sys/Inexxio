"""►►► **Das Paket einer freigegebenen MWST-Abrechnung** (Buchhaltung 1b) – alles, was Treuhänder oder ESTV sehen wollen. ◄◄◄

Ein ZIP: die Datei für die ESTV · ``Abrechnung.csv`` (jede Ziffer) · ``Posten.csv`` (jedes Papier dahinter) · ``Journal.csv`` (alle
Geldereignisse des Quartals) · ``Belege/`` (die Papiere selbst, mit den Ausfuhrnachweisen) · ``Pruefsummen.csv``. Die Zahlen kommen
aus der Freigabe, nicht aus einer neuen Rechnung.

* **Löhne bleiben draussen**: das Journal nennt sie ohne Betrag (so stehen sie dort), ihre Papiere liegen nicht bei.
* **Was fehlt, steht da** (``Pruefsummen.csv``: «fehlt») – ein gelöschtes Papier fällt nie still weg.
* Gesendet wird Stück für Stück (``stream``): im Speicher liegt immer nur eine Datei.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Iterable, Iterator, Optional

from sqlalchemy.orm import Session

from ..core import clock
from ..core.database import SessionLocal
from ..domain import money
from ..domain import vat_return as vr
from ..domain.errors import NotFound
from ..models import Attachment, Document, DocumentRef, MoneyEvent, MoneyLine, Order, UserProfile, Voucher
from . import attachments, objects, record_labels, vat_release

#: Diese Geldereignisse gehören zum Lohn: im Journal ohne Betrag, ihre Papiere nie im Paket.
WAGES = ("payroll", "payment_file")
_WORDS = {**money.EVENT_WORDS, "payroll": "Lohnlauf", "payment_file": "Zahlungsdatei Löhne", "expenses": "Spesen",
          "depreciation": "Abschreibung", "final": "Schlussrechnung"}


@dataclass(frozen=True)
class Paper:
    """Ein Papier des Pakets: sein Name darin und die Datei im Korb (leer = gelöscht)."""

    name: str
    file_id: Optional[int]


@dataclass(frozen=True)
class Package:
    name: str
    tables: list[tuple[str, bytes]]
    papers: list[Paper]


def _cell(value: Any) -> str:
    """Ein Feld – ein Text, der wie eine Formel beginnt, wird in der Tabelle nie ausgeführt."""
    if value is None:
        return ""
    text = " ".join(str(value).split())
    return f"'{text}" if isinstance(value, str) and text[:1] in ("=", "+", "-", "@") else text


def table(head: list[str], rows: Iterable[list[Any]]) -> bytes:
    """Eine Tabelle, die Excel richtig öffnet (Strichpunkt, UTF-8 mit Kennung)."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(head)
    writer.writerows([_cell(v) for v in row] for row in rows)
    return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8")


# ─── Die Tabellen ───────────────────────────────────────────────────────────────────────────────────

def _boxes(lines: list[dict]) -> bytes:
    return table(["Ziffer", "Bezeichnung", "Satz %", "Umsatz CHF", "Steuer CHF"], [
        [ln["box"], ln["word"], _num(ln["rate"]), _num(ln["net"] if ln["shows"] != "tax" else None),
         _num(ln["tax"] if ln["shows"] != "net" else None)] for ln in lines])


def _num(value: Any) -> Any:
    """Eine Zahl aus der eingefrorenen Freigabe – als Zahl, damit ein Minus ein Minus bleibt."""
    return None if value is None else vr.D(str(value))


def _items(lines: list[dict]) -> bytes:
    return table(["Ziffer", "Tag", "Was", "Datensatz", "Umsatz CHF", "Steuer CHF", "Hinweis"], [
        [ln["box"], i["day"], i["word"], i["object_id"], _num(i["net"] if ln["shows"] != "tax" else None),
         _num(i["tax"] if ln["shows"] != "net" else None), i["note"]] for ln in lines for i in ln["items"]])


def _journal(db: Session, events: list[MoneyEvent], orders: dict[int, int], docs: dict[int, Document]) -> bytes:
    lines: dict[int, list[MoneyLine]] = defaultdict(list)
    for ln in db.query(MoneyLine).filter(MoneyLine.money_event_id.in_([e.id for e in events])).order_by(MoneyLine.id):
        lines[ln.money_event_id].append(ln)
    names = record_labels.labels(db, {e.party_object_id for e in events if e.party_object_id})
    rows = []
    for e in events:
        party = names[e.party_object_id].name if e.party_object_id in names else ""
        doc = docs.get(e.document_id)
        head = [e.journal_no, e.doc_date, e.period.strftime("%Y-%m"), _WORDS.get(e.kind, e.kind), party, e.supplier_number,
                orders.get(e.voucher_id), doc.object_id if doc is not None else None, e.reason, e.currency, e.rate]
        rows += [[*head, ln.tax_code, ln.rate, ln.net, ln.tax, ln.net_chf, ln.tax_chf] for ln in lines[e.id]] or [
            [*head, *[None] * 6]]
    return table(["Journal", "Belegdatum", "Periode", "Art", "Partei", "Nummer des Lieferanten", "Auftrag", "Dokument", "Grund",
                  "Währung", "Kurs", "Steuercode", "Satz %", "Netto", "Steuer", "Netto CHF", "Steuer CHF"], rows)


# ─── Die Papiere ────────────────────────────────────────────────────────────────────────────────────

def _file_name(doc: Document) -> str:
    """«100000123 Rechnung Muster AG.pdf» – ohne Zeichen, die ein Computer im Namen nicht mag."""
    words = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", f"{doc.art} {doc.name}")
    end = re.search(r"\.[A-Za-z0-9]{1,5}$", doc.filename or "")
    return f"Belege/{doc.object_id} {' '.join(words.split())[:100].strip(' .')}{end.group() if end else ''}"


def papers_of(db: Session, events: list[MoneyEvent], lines: list[dict], orders: dict[int, int]) -> list[Paper]:
    """Jedes Papier hinter den Posten und den Geldereignissen, dazu die Ausfuhrnachweise ihrer Aufträge."""
    named = {i["object_id"] for ln in lines for i in ln["items"] if i["object_id"]}
    ids = {e.document_id for e in events if e.document_id and e.kind not in WAGES}
    proofs = db.query(DocumentRef.document_id).filter(DocumentRef.field == "money.export_proof", DocumentRef.is_active,
                                                      DocumentRef.object_id.in_(set(orders.values())))
    ids |= {i for (i,) in proofs}
    docs = db.query(Document).filter(Document.id.in_(ids) | Document.object_id.in_(named)).order_by(Document.object_id)
    return [Paper(_file_name(d), d.file_id if d.deleted_at is None else None) for d in docs]


def papers_in(db: Session, object_id: int, wanted: list[tuple[str, str]]) -> list[Paper]:
    """Die Papiere in Pflichtfeldern eines Datensatzes – je Feld, dessen Teil so beginnt."""
    out = []
    for field, part in wanted:
        rows = db.query(Document).join(DocumentRef, DocumentRef.document_id == Document.id).filter(
            DocumentRef.object_id == object_id, DocumentRef.field == field, DocumentRef.is_active, DocumentRef.part.startswith(part),
            Document.deleted_at.is_(None)).order_by(Document.object_id)
        out += [Paper(_file_name(d), d.file_id) for d in rows]
    return out


def paper_of(db: Session, object_id: int) -> list[Paper]:
    """Ein einzelnes Papier, nach seiner Nummer."""
    return [Paper(_file_name(d), d.file_id) for d in db.query(Document).filter(Document.object_id == object_id, Document.deleted_at.is_(None))]


def package(db: Session, actor: UserProfile, object_id: int, release_id: int) -> Package:
    """►► **Was ins Paket gehört** – gelesen, bevor das erste Stück hinausgeht. ◄◄"""
    company, row = vat_release.one(db, actor, object_id, release_id)
    events = db.query(MoneyEvent).filter(
        MoneyEvent.company_object_id == company.object_id, MoneyEvent.period >= row.quarter,
        MoneyEvent.period < vr.next_start(row.quarter)).order_by(MoneyEvent.journal_no).all()
    vouchers = {e.voucher_id for e in events if e.voucher_id}
    orders = dict(db.query(Voucher.id, Order.object_id).join(Order, Order.id == Voucher.order_id).filter(
        Voucher.id.in_(vouchers)).all())
    docs = {d.id: d for d in db.query(Document).filter(Document.id.in_({e.document_id for e in events if e.document_id}))}
    file = db.query(Document).filter(Document.id == row.document_id).one()
    lines = row.data["lines"]
    name = f"MWST-{vr.quarter_of(row.quarter)}-{objects.obj_nr(company.object_id)}-{row.n}"
    return Package(name, [("Abrechnung.csv", _boxes(lines)), ("Posten.csv", _items(lines)),
                          ("Journal.csv", _journal(db, events, orders, docs))],
                   [Paper(f"{name}.xml", file.file_id), *papers_of(db, events, lines, orders)])


# ─── Senden ─────────────────────────────────────────────────────────────────────────────────────────

class _Sink(io.RawIOBase):
    """Nimmt, was das ZIP schreibt, und gibt es Stück für Stück weiter."""

    def __init__(self) -> None:
        self.parts: list[bytes] = []

    def writable(self) -> bool:
        return True

    def write(self, data: Any) -> int:
        self.parts.append(bytes(data))
        return len(data)

    def take(self) -> bytes:
        out, self.parts = b"".join(self.parts), []
        return out


def _read(file_id: Optional[int]) -> Optional[bytes]:
    """Die Bytes eines Papiers – ``None``, wenn es sie nicht mehr gibt. Ein Speicher, der gerade nicht antwortet, bricht den
    Download ab: ein halbes Paket sähe aus wie ein ganzes."""
    if file_id is None:
        return None
    with SessionLocal() as db:
        att = db.get(Attachment, file_id)
        try:
            return attachments.bytes_of(att) if att is not None else None
        except NotFound:
            return None


def stream(p: Package) -> Iterator[bytes]:
    """►► **Das ZIP, Stück für Stück** – zuletzt die Prüfsummen aller Dateien darin. ◄◄"""
    sink = _Sink()
    sums: list[list[Any]] = []
    with zipfile.ZipFile(sink, "w", zipfile.ZIP_DEFLATED) as z:                      # type: ignore[arg-type]
        for name, raw in [*p.tables, *((x.name, None) for x in p.papers)]:
            if raw is None:
                raw = _read(next(x.file_id for x in p.papers if x.name == name))
            if raw is not None:
                z.writestr(f"{p.name}/{name}", raw)
            sums.append([name, hashlib.sha256(raw).hexdigest() if raw is not None else "fehlt"])
            yield sink.take()
        z.writestr(f"{p.name}/Pruefsummen.csv", table(["Datei", "SHA-256"], sums))
    yield sink.take()


def file_name(p: Package) -> str:
    return f"{p.name} {clock.today():%Y-%m-%d}.zip"
