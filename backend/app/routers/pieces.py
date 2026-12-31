"""Das Stück – Eingang am Artikel, Ort, Sperre, Verschrotten, im Auftrag (Neubau E9, ``services/pieces``)."""

from decimal import Decimal
from typing import Optional

from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..domain import piece as dp
from ..models import Document, MoneyEvent, Order, Piece, PieceRemoval, UserProfile
from ..schemas.common import NamedRef
from ..schemas.piece import BlockIn, GripIn, LetGoIn, MakeIn, LinkOut, MoveIn, OpenLineOut, OrderPieceRow, PieceHit, PieceIn, PieceListed, PieceNameIn, PieceOut, PieceRow, PlateOut, ReasonIn, RelatedOut, ReturnIn, SplitIn, StockOut
from ..services import articles, documents, finish, going_out, loops, objects, orders, piece_owner, piece_release, pieces, plates, recall, record_labels, removals, sites, uses, versions

router = APIRouter(prefix="/api/v1/erp", tags=["pieces"])


def _names(db: Session, ids) -> dict[int, NamedRef]:
    found = record_labels.labels(db, [i for i in ids if i])
    return {i: NamedRef(object_id=i, name=r.name) for i, r in found.items()}


def _units(db: Session, rows: list[Piece]) -> dict[tuple[int, int], str]:
    keys = {(p.article_object_id, p.version_n) for p in rows}
    out = {}
    for a, n in keys:
        v = versions.by_n(db, a, n)
        out[(a, n)] = str((v.content or {}).get("unit") or "") if v is not None else ""
    return out


def rows_of(db: Session, rows: list[Piece]) -> list[PieceRow]:
    """Stücke als Zeilen – alle zusammen gelesen (eine Lesestelle, Einstand je Auftrag einmal)."""
    seen = pieces.facts_of(db, rows)
    cost = pieces.costs(db, rows)
    names = _names(db, {s.holder for s in seen.values()})
    units, locked = _units(db, rows), pieces.version_locked(db, rows)
    return [PieceRow(object_id=p.object_id, designation=p.designation, version_nr=objects.version_nr(p.article_object_id, p.version_n),
                     content=p.content, rest=seen[p.id].rest, unit=units[(p.article_object_id, p.version_n)], lot=p.lot, origin=p.origin,
                     state=seen[p.id].state, holder=names.get(seen[p.id].holder), cost=cost[p.id],
                     version_locked=p.id in locked,
                     created_at=p.created_at)
            for p in rows]


def view(db: Session, found: Piece, viewer: UserProfile) -> PieceOut:
    """Ein Stück, wie man es sieht – Ort und Kette, Herkunft, Eigentum, Sperre, Schloss «Verschrotten»."""
    row = rows_of(db, [found])[0]
    s = pieces.seen(db, found)
    order = db.get(Order, s.order.order_id) if s.order else None
    theirs, since = piece_owner.now(db, found)
    names = _names(db, [h.object_id for h in s.facts.chain] + [found.object_id, found.article_object_id, theirs or 0, *_parties(db, found),
                                                                 found.company_object_id,
                                                                 found.party_object_id or 0,
                                                                 order.object_id if order else 0])
    mark = pieces.mark_of(db, found)
    back = pieces.restore_problem(db, viewer, found) if s.state in dp.GONE else None
    held = piece_release.hold(db, found)
    stays = piece_release.lift_problem(db, viewer, found, held)
    cert = documents.field_document(db, found.object_id, pieces.CERTIFICATE_FIELD)
    guide = documents.field_document(db, found.object_id, "device.manual")
    checker = pieces.checker_of(db, found)
    paper = pieces.paper_state(db, found, checker.object_id if checker else None)
    why = pieces.scrap_problem(db, viewer, found)
    value = row.cost
    needs_paper = checker is not None and checker.object_id != viewer.object_id \
        and (value is None or value >= dp.LOSS_LIMIT)
    v = versions.by_n(db, found.article_object_id, found.version_n)
    sold_in = finish.sold_order(db, found)
    owner = _owner(db, found, s.facts.sold, theirs)
    cover = finish.cover(db, found)
    let = loops.rented(db, [found]).get(found.id) if s.state == "rented" else None
    return PieceOut(
        rented=_names(db, [let.root.object_id])[let.root.object_id] if let else None,
        rented_since=let.since if let else None,
        **row.model_dump(), name=names[found.object_id].name if found.object_id in names else "",
        article=names.get(found.article_object_id, NamedRef(object_id=found.article_object_id)),
        chain=[names.get(h.object_id, NamedRef(object_id=h.object_id)) for h in s.facts.chain],
        company=names.get(found.company_object_id), party=names.get(found.party_object_id or 0),
        owner=names.get(owner or 0), foreign=theirs is not None and owner == theirs,
        belongs=names.get(theirs or 0), belongs_since=since, may_own=piece_owner.problem(db, found) is None, gone=piece_owner.gone(db, found), tag=pieces.tag_url(found), order=names.get(order.object_id) if order else None, reason=found.reason,
        mark_reason=mark.reason if mark is not None and mark.kind != "released" else None,
        certificate=NamedRef(object_id=cert.object_id, name=cert.name or "") if cert else None,
        manual=NamedRef(object_id=guide.object_id, name=guide.name or "") if guide else None,
        needs_certificate=pieces.trace_needs(dict(v.content or {}))[1] if v is not None else False,
        line=_line_text(db, found), bill=_bill_of(db, found), may_line=pieces.line_problem(db, found) is None,
        may_block=(free_to := s.state not in (*dp.GONE, "blocked")), related=_related(db, found) if free_to else [],
        may_unblock=s.state == "blocked" and stays is None,
        unblock_problem=stays if s.state == "blocked" else None, release_note=piece_release.note(db, found, held),
        may_return=finish.return_problem(db, found) is None,
        sold_order=_names(db, [sold_in]).get(sold_in) if sold_in else None,
        may_split=pieces.may_split(s), may_restore=s.state in dp.GONE and back is None, restore_problem=back,
        may_scrap=why is None, scrap_problem=why,
        may_paper=needs_paper and s.state not in dp.GONE and paper.state in ("none", "declined"),
        paper=NamedRef(object_id=paper.number) if paper.number else None, paper_state=paper.state,
        unchecked=going_out.shown(db, found), delivered=cover.delivered, legal_until=cover.legal_until, warranty_until=cover.warranty_until,
        work_from=cover.work_from, work_until=cover.work_until,
        **_links(db, found))


def _related(db: Session, found: Piece) -> list[RelatedOut]:
    """Was beim Sperren zur Wahl steht, und wo es ist."""
    rows = pieces.related(db, found)
    if not rows:
        return []
    seen, units = pieces.facts_of(db, rows), pieces.units(db, rows)
    into = {x.use.piece_id: x.piece or x.order for x in uses.inside(db, [p.id for p in rows if seen[p.id].facts.used])}
    ends = {i: s.facts.chain[-1].object_id for i, s in seen.items() if s.facts.chain}
    firm, _ = recall.parties(db, set(ends.values()))                # beim Kunden zählt seine Firma
    names = _names(db, {*into.values(), *firm.values()})
    out = []
    for p in rows:
        chain = seen[p.id].facts.chain
        out.append(RelatedOut(object_id=p.object_id, content=p.content, unit=units[p.id], outside=p.id not in into and dp.outside(chain),
                              place=names.get(into.get(p.id) or firm.get(ends.get(p.id)))))
    return out


def _owner(db: Session, found: Piece, sold: Optional[str], theirs: Optional[int]) -> Optional[int]:
    """►► **Wem es gehört** (R15) – uns, der Partei des Belegs, auf dem es steht, nach einem Ausbau dem Kunden des
    Geräts, oder jemand anderem, dessen Stück bei uns liegt («Gehört»). ◄◄"""
    if dp.owned_by_us(found.origin, sold):
        return theirs or found.company_object_id
    parties = _parties(db, found) if sold == "party" else []
    return parties[0] if parties else found.party_object_id


def _parties(db: Session, found: Piece) -> list[int]:
    """Die Partei, der das Stück gehören kann: die des Belegs (E13), sonst die des Auftrags, der es ausbaute (E14)."""
    sold = finish.on_line(db, [found.id]).get(found.id)
    if sold:
        return [sold[1].party_object_id]
    return [o.party_object_id for r, _, t, o in removals.of_piece(db, found) if t.id == found.id and not r.ours][-1:]


def _links(db: Session, found: Piece) -> dict[str, list[LinkOut]]:
    """Steckt in · enthält · wo steckt das Los (E12) – dieselben Entnahmen von beiden Seiten."""
    inside = uses.inside(db, [found.id])
    contains = uses.contains(db, found)
    lot = uses.inside(db, [p.id for p in uses.lot_pieces(db, found)]) if found.lot else []
    every = inside + contains + lot
    names = _names(db, {x.piece for x in every if x.piece} | {x.order for x in every})
    sources = db.query(Piece).filter(Piece.id.in_({x.use.piece_id for x in every})).all() if every else []
    units = _units(db, sources)
    unit_of = {p.id: units[(p.article_object_id, p.version_n)] for p in sources}

    def out(rows: list[uses.Link]) -> list[LinkOut]:
        return [LinkOut(piece=names.get(x.piece, NamedRef(object_id=x.piece)) if x.piece else None,
                        quantity=x.quantity, unit=unit_of.get(x.use.piece_id, ""),
                        order=names.get(x.order, NamedRef(object_id=x.order)), at=x.use.created_at)
                for x in rows]
    return {"inside": out(inside), "contains": out(contains), "lot_inside": out(lot), **_removals(db, found)}


def _removals(db: Session, found: Piece) -> dict[str, list[LinkOut]]:
    """Ausgebaut (E14): was aus diesem Stück kam, und das Gerät, aus dem es selbst kam."""
    rows = removals.of_piece(db, found)
    names = _names(db, {p.object_id for _, d, t, _ in rows for p in (d, t)} | {o.object_id for *_, o in rows})
    units = _units(db, [t for _, _, t, _ in rows])

    def out(r: PieceRemoval, other: Piece, part: Piece, order: Order) -> LinkOut:
        return LinkOut(piece=names.get(other.object_id, NamedRef(object_id=other.object_id)), quantity=r.quantity,
                       unit=units[(part.article_object_id, part.version_n)],
                       order=names.get(order.object_id, NamedRef(object_id=order.object_id)), at=r.created_at)
    return {"removed": [out(r, t, t, o) for r, d, t, o in rows if d.id == found.id],
            "removed_from": [out(r, d, t, o) for r, d, t, o in rows if t.id == found.id]}


def _line_text(db: Session, found: Piece) -> Optional[str]:
    if found.voucher_line_id is None:
        return None
    line, voucher = pieces.line_place(db, found.voucher_line_id)
    who = record_labels.labels(db, [voucher.party_object_id]).get(voucher.party_object_id)
    gone = "" if pieces.bill_live(db, line) else ", gegengebucht"
    return f"{line.text} ({who.name if who else ''}{gone})"


def _bill_of(db: Session, found: Piece) -> Optional[NamedRef]:
    """Die Lieferantenrechnung, aus der das Stück seinen Einstand hat – das Dokument und die Nummer des Lieferanten."""
    if found.voucher_line_id is None:
        return None
    line, _ = pieces.line_place(db, found.voucher_line_id)
    bill = db.get(MoneyEvent, line.money_event_id) if line.money_event_id else None
    doc = db.get(Document, bill.document_id) if bill is not None and bill.document_id else None
    if doc is None:
        return None
    return NamedRef(object_id=doc.object_id, name=f"Lieferantenrechnung {bill.supplier_number or ''}".strip())


@router.get("/pieces", response_model=list[PieceHit])
def search_pieces(q: str = Query("", max_length=200, description="Nummer oder Bezeichnung des Stücks, Nummer oder Name seines Artikels (Teil)."),
                  purpose: Literal["grip", "place"] = Query(..., alias="for", description=(
                      "Wozu: grip = im Auftrag greifen (frei bei uns zuerst) | place = Ort zum Umlagern "
                      "(Lagerplätze zuerst).")),
                  db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Stücke suchen, zu einem Zweck – je Treffer der Zustand; verschrottete nicht (``pieces.search``)."""
    found = pieces.search(db, q, purpose)
    rows = rows_of(db, [s.piece for s in found])
    names = record_labels.labels(db, [r.object_id for r in rows])
    return [PieceHit(**r.model_dump(), name=names[r.object_id].name if r.object_id in names else "") for r in rows]


@router.get("/pieces/list", response_model=list[PieceListed])
def list_pieces(q: str = Query("", max_length=200, description="Nummer oder Bezeichnung des Stücks, Nummer oder Name seines Artikels (Teil)."),
                limit: int = Query(100, ge=1, le=200, description="Höchstens so viele."),
                offset: int = Query(0, ge=0, description="Ab dem wievielten."),
                db: Session = DB, _: UserProfile = Depends(require_employee)):
    """Alle Stücke, das jüngste zuerst, seitenweise – mit ``q`` nur, was Nummer, Bezeichnung oder Artikel trifft."""
    rows = pieces.listing(db, q, limit, offset)
    seen = pieces.facts_of(db, rows)
    names = _names(db, [p.object_id for p in rows])
    return [PieceListed(object_id=p.object_id, name=(names[p.object_id].name or "") if p.object_id in names else "",
                        state=seen[p.id].state) for p in rows]


@router.get("/pieces/{object_id}", response_model=PieceOut)
def get_piece(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Ein Stück: Artikel und Fassung, Ort mit der Kette der Halter, Herkunft, Einstand, Zustand, Sperre."""
    return view(db, pieces.get(db, object_id), viewer)


@router.get("/articles/{object_id}/pieces", response_model=StockOut)
def article_stock(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Der Bestand eines Artikels: «frei bei uns» (R14), je Zustand, die Stücke – und ob Stücke entstehen können."""
    found = articles.get(db, object_id)
    rows = pieces.of_article(db, found.object_id)
    listed = rows_of(db, rows)
    free = sum((r.rest for r in listed if r.state == "free" and not r.version_locked), Decimal(0))
    by_state: dict[str, int] = {}
    for r in listed:
        by_state[r.state] = by_state.get(r.state, 0) + 1
    current = articles.valid(db, found)
    content = dict(current.content or {}) if current else {}
    lot, cert = pieces.trace_needs(content)
    firm = sites.find_operator(db)
    return StockOut(free=free, unit=str(content.get("unit") or ""), min_stock=found.min_stock,
                    below=found.min_stock is not None and found.min_stock > 0 and free < found.min_stock,
                    by_state=by_state, pieces=listed[:200], may_receive=current is not None,
                    receive_problem=None if current else "Zuerst eine Fassung freigeben – danach entstehen Stücke.",
                    needs_lot=lot, needs_certificate=cert,
                    company=NamedRef(object_id=firm.object_id, name=sites.legal_name(firm)) if firm else None)


@router.get("/articles/{object_id}/pieces/lines", response_model=list[OpenLineOut])
def open_lines(object_id: int, party: int, company: Optional[int] = None, db: Session = DB,
               viewer: UserProfile = Depends(require_employee)):
    """Die Ware-Zeilen der gebuchten Lieferantenrechnungen dieses Lieferanten, auf denen noch etwas eingehen kann –
    zur Wahl beim Eingang (daraus der Einstand)."""
    found = articles.get(db, object_id)
    return [OpenLineOut(**vars(x)) for x in pieces.open_lines(db, found, company, party)]


@router.post("/articles/{object_id}/pieces", response_model=list[PieceRow], status_code=201)
def receive(object_id: int, body: PieceIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Stücke eines Artikels entstehen lassen: Eingang vom Lieferanten (Los und Zeugnis nach Rückverfolgung, die
    Belegzeile für den Einstand), vom Kunden oder gefunden (mit Grund) – je Stück eine Nummer."""
    made = pieces.receive(db, actor, articles.get(db, object_id), pieces.Incoming(**body.model_dump()))
    return rows_of(db, made)


@router.patch("/pieces/{object_id}", response_model=PieceOut)
def name_piece(object_id: int, body: PieceNameIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Bezeichnung eines Stücks setzen, ändern oder leeren (sie steht in seinem Namen voran), sagen, wem es gehört
    und seit wann, wenn es bei uns liegt und nicht uns gehört, und die Belegzeile nachtragen, wenn die Lieferantenrechnung
    nach der Ware kam."""
    found = pieces.get(db, object_id)
    if "designation" in body.model_fields_set:
        pieces.describe(db, actor, found, body.designation)
    if body.model_fields_set & {"owner", "since"}:
        owner = body.owner if "owner" in body.model_fields_set else piece_owner.now(db, found)[0]
        piece_owner.change(db, actor, found, owner, body.since, body.sure)
    if body.line is not None:
        pieces.set_line(db, actor, found, body.line)
    return view(db, found, actor)


@router.post("/pieces/{object_id}/move", response_model=PieceOut)
def move_piece(object_id: int, body: MoveIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein Stück umlagern – an einen Lagerplatz (Stück), zu einer Person oder Firma; ohne Zyklus. Hinaus
    geht, was offen ist, nur mit Grund (gesperrt, ohne gute Prüfung, offene Arbeit, offenes Geld); Gesperrtes nie als erste Lieferung."""
    found = pieces.move_by_hand(db, actor, pieces.get(db, object_id), body.holder, scanned=body.scanned, reason=body.reason)
    return view(db, found, actor)


@router.post("/pieces/{object_id}/block", response_model=PieceOut)
def block_piece(object_id: int, body: BlockIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein Stück mit Grund sperren – es zählt nicht mehr als frei; auf Wunsch mit dem, was davon abgeteilt wurde (`also`). Hat ein
    Kunde etwas davon, entsteht der Rückruf (GET /erp/recalls/{nr})."""
    return view(db, pieces.block(db, actor, pieces.get(db, object_id), body.reason, body.also), actor)


@router.post("/pieces/{object_id}/split", response_model=PieceOut)
def split_piece(object_id: int, body: SplitIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Einen Teil eines Stücks abteilen – ein neues Stück am selben Ort mit demselben Zeugnis; der Rest bleibt im Stück. Frei bei
    uns oder in seinem laufenden Auftrag: dort steht, was am Ganzen gemacht und geprüft ist, auch am Teil."""
    return view(db, pieces.split(db, actor, pieces.get(db, object_id), body.quantity), actor)


@router.post("/pieces/{object_id}/unblock", response_model=PieceOut)
def unblock_piece(object_id: int, body: ReasonIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Sperre eines Stücks mit Grund aufheben."""
    return view(db, pieces.unblock(db, actor, pieces.get(db, object_id), body.reason), actor)


@router.post("/pieces/{object_id}/return", response_model=PieceOut)
def return_piece(object_id: int, body: ReturnIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein verkauftes Stück zurücknehmen – es gehört wieder uns und liegt bei uns, frei oder gesperrt. Das Geld geht getrennt
    zurück: Gutschrift oder Erstattung am Auftrag (`sold_order`)."""
    found = pieces.get(db, object_id)
    finish.take_back(db, actor, found, reason=body.reason, blocked=body.blocked, holder=body.holder, scanned=body.scanned)
    return view(db, found, actor)


@router.post("/pieces/{object_id}/scrap", response_model=PieceOut)
def scrap_piece(object_id: int, body: ReasonIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein Stück verschrotten – danach geschieht an ihm nichts mehr; ab CHF 500 oder ohne Preis nur mit dem unterschriebenen Auftrag der zweiten
    Person (T12)."""
    return view(db, pieces.scrap(db, actor, pieces.get(db, object_id), body.reason), actor)


@router.post("/pieces/{object_id}/scrap/undo", response_model=PieceOut)
def restore_piece(object_id: int, body: ReasonIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein Verschrotten aus Versehen (oder «gab es nie») zurücknehmen – mit Grund, beides bleibt im Verlauf; danach ist das Stück,
    wo es davor war, auch im Auftrag. Wurde es zu zweit verschrottet, nimmt es nur die zweite Person zurück (T12)."""
    return view(db, pieces.restore(db, actor, pieces.get(db, object_id), body.reason), actor)


@router.post("/pieces/{object_id}/scrap/paper", response_model=NamedRef, status_code=201)
def scrap_paper(object_id: int, body: ReasonIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Den Auftrag zum Verschrotten für die zweite Person erstellen – ein Papier mit ihrem Unterschriftsblock; um die
    Unterschrift bittet eine Mail."""
    doc = pieces.scrap_paper(db, actor, pieces.get(db, object_id), body.reason)
    return NamedRef(object_id=doc.object_id, name=doc.name or "")


@router.get("/pieces/{object_id}/label", response_class=HTMLResponse)
def piece_label(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Das Etikett eines Stücks (62 × 29 mm): QR auf die Geräteseite, Nummer, Artikel und Los – zum Drucken im Browser."""
    return HTMLResponse(plates.label_html(db, pieces.get(db, object_id)))


@router.get("/pieces/{object_id}/plates", response_model=list[PlateOut])
def piece_plates(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Die Schilder eines Stücks und, was zu jedem noch fehlt."""
    found = pieces.get(db, object_id)
    return [PlateOut(kind=k, name=p.name, use=p.use, size=f"{p.width} × {p.height} mm", problem=plates.plate_problem(db, found, k))
            for k, p in plates.PLATES.items()]


@router.get("/pieces/{object_id}/plate/{kind}", response_class=HTMLResponse)
def piece_plate(object_id: int, kind: str, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Ein Schild in wahrer Grösse, zum Drucken oder als PDF für die Gravur."""
    return HTMLResponse(plates.plate_html(db, pieces.get(db, object_id), kind))


def order_rows(db: Session, order: Order) -> list[OrderPieceRow]:
    held = pieces.of_order(db, order)
    by_id = pieces.by_hand(db, order, held)
    hands = {p.object_id: by_id[p.id] for p in held}
    return [OrderPieceRow(**r.model_dump(), may_let_go=hands[r.object_id].problem("x") is None, never_was=hands[r.object_id].made)
            for r in rows_of(db, held)]


@router.get("/orders/{object_id}/pieces", response_model=list[OrderPieceRow])
def order_pieces(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Die Stücke, die in einem Auftrag stecken."""
    return order_rows(db, orders.get(db, object_id))


@router.post("/orders/{object_id}/pieces", response_model=list[OrderPieceRow], status_code=201)
def grip_piece(object_id: int, body: GripIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein Stück in den Auftrag nehmen – in höchstens einem laufenden (R8); ein gesperrtes nur mit Grund (R17)."""
    order = orders.get(db, object_id)
    pieces.grip(db, actor, order, pieces.get(db, body.piece), body.reason)
    return order_rows(db, order)


@router.post("/orders/{object_id}/pieces/new", response_model=list[OrderPieceRow], status_code=201)
def make_pieces(object_id: int, body: MakeIn, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die neuen Stücke eines Auftrags anlegen, dessen Vorlage mit «Neue Stücke» beginnt und Geld vorher verlangt – einmal, erst nach Zusage bzw. Anzahlung (T2)."""
    order = orders.get(db, object_id)
    orders.make(db, actor, order, body.article, body.count)
    return order_rows(db, order)


@router.post("/orders/{object_id}/pieces/{piece}/release", response_model=list[OrderPieceRow])
def let_go(object_id: int, piece: int, body: LetGoIn = LetGoIn(), db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Ein Stück aus dem Auftrag nehmen: falsch gegriffen, es ist wieder frei. Hier angelegt und nie begonnen (zu viel getippt):
    mit Grund, dann gab es dieses Stück nie. Angefangenes bleibt im Auftrag – abschliessen, sperren oder verschrotten."""
    order = orders.get(db, object_id)
    pieces.let_go_by_hand(db, actor, order, [pieces.get(db, i) for i in dict.fromkeys([piece, *body.also])], body.reason)
    return order_rows(db, order)

