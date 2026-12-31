"""Dokumente im ERP – nur für das Personal (``services/documents``, ``services/access``).

Freigeben ist **ein** ``POST`` mit der Datei (oder den gescannten Seiten), Art, Name und
Referenzen. Davor gibt es nichts: der Entwurf lebt im Browser.
"""

import json
from dataclasses import replace
from datetime import date
from typing import Any, Callable, Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from ..core.auth import require_employee
from ..core.database import DB
from ..domain import documents as dd, file_text, step
from ..models import Document, UserProfile
from ..schemas.documents import (
    DeleteIn, DocumentDetail, DocumentRefOut, DocumentSummary, FieldOut, FiledOut, ProposalOut,
    ProposedRef, RecordOut, RefIn, RequirementOut, SignerOut, SignerState, TargetIn,
    TemplateIn, ComposeIn, ComposeOut, ViewerOut, ModelOut, ModelDim, PageOut,
)
from ..schemas.communication import ViewersIn
from ..schemas.finish import ValidUntilIn
from ..services import log
from ..services import (access, ai, articles, communication, composing, a4, documents as docs, fields, legal, paper_pdf,
                        people, reading, record_labels, signing, sites)
from ..services import conformity, pages, pieces, requirements as reqs, step_documents, translating, unsent
from ..services import viewers as lock
from ..domain.errors import Conflict, Invalid
from ..domain import policy

router = APIRouter(prefix="/api/v1/erp/documents", tags=["documents"])


def _refs_out(refs: list, names: dict) -> list[DocumentRefOut]:
    """Die Referenzen eines Dokuments mit Typ und Name des Datensatzes."""
    return [DocumentRefOut(
        id=r.id, object_id=r.object_id, part=r.part, field=r.field,
        field_label=dd.FIELDS.get(r.field) if r.field else None,
        type=names[r.object_id].type if r.object_id in names else None,
        label=names[r.object_id].label if r.object_id in names else str(r.object_id))
        for r in refs]


def summary(doc: Document, status: str, q: str = "") -> DocumentSummary:
    return DocumentSummary(object_id=doc.object_id, art=doc.art, name=doc.name, status=status,
                           source=doc.source, mime=doc.mime, created_at=doc.created_at,
                           snippet=docs.snippet(doc, q) if q else None,
                           locked=doc.viewers is not None, language=doc.language,
                           lock=list(doc.viewers) if doc.viewers is not None else None)


def summaries(db: Session, found: list[Document], q: str = "") -> list[DocumentSummary]:
    """Die Kacheln – Unterschriften je in EINER Abfrage für alle."""
    sigs = docs.signatures_of(db, (d.id for d in found))
    at = docs.hanging_at(db, (d.id for d in found))
    return [summary(d, docs.status_of(d, sigs[d.id], at[d.id]), q) for d in found]


def _blocks(raw: Optional[bytes], doc: Document) -> list[int]:
    """Wer auf dem Papier einen Unterschriftsblock hat (``a4.signers_on``)."""
    if not raw or doc.mime != "text/html":
        return []
    return a4.signers_on(raw.decode("utf-8", "replace"))


def _unsent(db: Session, doc: Document) -> dict:
    """An wen dieses Papier noch gehört, und ob das per Mail geht."""
    paper = unsent.of(db, doc)
    if paper is None:
        return {}
    party = people.by_object_id(db, paper.party)
    return {"unsent_to": ViewerOut(object_id=paper.party, name=people.name(party)),
            "unsent_by_mail": party is not None and bool(party.email)}


def detail(db: Session, doc: Document, viewer: Optional[UserProfile] = None) -> DocumentDetail:
    refs = docs.refs_of(db, [doc.id])[doc.id]
    sigs = docs.signatures_of(db, [doc.id])[doc.id]
    names = docs.label_refs(db, refs)
    raw = None
    if doc.file_id is not None and doc.mime == "text/html":
        raw = docs.raw_of(db, doc)
    at = docs.hanging_at(db, [doc.id])[doc.id]
    blocks = _blocks(raw, doc)
    base = summary(doc, docs.status_of(doc, sigs, at, blocks))
    html = (signing.signed_html(raw.decode("utf-8", "replace"), sigs, doc.object_id) if raw
            else legal.html_of(db, doc))
    url = docs.erp_url(db, doc)
    return DocumentDetail(
        **base.model_dump(), refs=_refs_out(refs, names),
        file_url=url, pdf_url=paper_pdf.link(url, html), filename=doc.filename, byte_size=doc.byte_size,
        pages=pages.count(doc.text),
        created_by=people.name_by_id(db, doc.created_by),
        deleted_at=doc.deleted_at, deleted_by=people.name_by_id(db, doc.deleted_by),
        delete_reason=doc.delete_reason, delete_problem=docs.delete_problem(db, doc),
        signers=[SignerState(**x) for x in signing.signers(
            db, doc, sigs, blocks, at, viewer.object_id if viewer else None)],
        hangs_at=at,
        html=html,
        read_later=(docs.unread(doc) and ai.ready()
                    and (doc.mime in ai.IMAGE_TYPES or doc.mime == "application/pdf")),
        viewers=None if doc.viewers is None else [
            ViewerOut(object_id=i, name=n) for i, n in lock.names(db, doc.viewers)],
        may_lock=viewer is not None and lock.change_problem(db, viewer, doc.created_by) is None,
        stamp=docs.stamp_of(db, doc), valid_until=doc.valid_until, lead_days=doc.lead_days,
        valid_until_problem=docs.validity_problem(doc), **_unsent(db, doc),
        may_translate=translating.translate_problem(doc) is None, confidential=bool(access.closed(db, [doc])),
    )


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    search: str = Query("", description="Nummer, Art, Name oder ein Wort aus dem gelesenen Text"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = DB, user: UserProfile = Depends(require_employee),
):
    """Der Feed «Dokument» – seitenweise, durchsucht auf dem Server (wie jede Liste des Feeds)."""
    found = docs.search(db, user, search, limit=limit, offset=offset)
    return summaries(db, found, search)


@router.get("/targets", response_model=list[RecordOut])
def search_targets(q: str = "", db: Session = DB,
                   user: UserProfile = Depends(require_employee)):
    """Ein Datensatz für eine Referenz – Nummer ODER Name. **Auch ein Dokument** (eine
    abgelöste Fassung hängt am neuen, eine Anlage an ihrem Vertrag) – nur, was ich sehen darf."""
    found = record_labels.numbers(db, q)
    # Diese Dokumente darf die Person sehen: hier heissen auch vertrauliche bei ihrem Namen.
    mine = {d.object_id: d for d in docs.search(db, user, q, limit=10)} if q.strip() else {}
    named = [replace(r, name=record_labels.document_name(mine[r.object_id])) if r.object_id in mine else r
             for r in record_labels.named(db, found + list(mine))]
    return [RecordOut(object_id=r.object_id, type=r.type, label=r.label) for r in named]


@router.get("/of/{object_id}", response_model=list[DocumentSummary])
def documents_of(object_id: int, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Die Kacheln unten an einem Datensatz (Regel 4) – je Kachel, welches Pflichtfeld des
    Datensatzes sie füllt (ein Feld zeigt sein Dokument, ohne danach zu suchen)."""
    found = docs.shown_on(db, object_id, user)
    out = summaries(db, found)
    refs = docs.refs_of(db, (d.id for d in found))
    for doc, row in zip(found, out):
        row.fields = [r.field for r in refs[doc.id] if r.object_id == object_id and r.field]
    return out


def _json(raw: str, field: str, make: Callable[[Any], Any]) -> Any:
    """Ein Wert, der in der Form als JSON-Text kommt – leer: keiner; unlesbar: der Satz am Feld."""
    try:
        return make(json.loads(raw)) if raw else None
    except (KeyError, TypeError, ValueError) as exc:
        raise Invalid(f"«{field}» ist nicht lesbar – erwartet wird JSON wie in der Beschreibung.", field=field) from exc


def _upload(files: list[UploadFile]) -> tuple[bytes, str, Optional[str]]:
    """Eine Datei – oder mehrere gescannte Seiten, die EIN PDF werden (``docs.one_file``; die
    Handler sind ``def``: gelesen wird synchron aus der gepufferten Datei, im Threadpool)."""
    return docs.one_file([(f.file.read(), f.content_type or "", f.filename) for f in files])


#: **Die Datei eines Entwurfs** – im Vorschlag der KI steht statt der Bytes ihr Schlüssel im Korb.
FILES = ("Die Datei – mehrere gescannte Seiten werden ein PDF. In einem Vorschlag statt dessen "
         "`file`: der Schlüssel der Datei aus dem Gespräch («Schlüssel …») oder aus "
         "`datei_ablegen` (Claude über MCP); die Person gibt sie im Entwurf frei.")


@router.post("", response_model=FiledOut, status_code=201)
def file_document(
    files: list[UploadFile] = File(..., description=FILES),
    art: str = Form(..., description=f"Die Art, z. B. «Lieferantenrechnung», «Visitenkarte» "
                                     f"(höchstens {dd.ART_MAX} Zeichen)."),
    name: str = Form(..., description=f"Der Name, z. B. «RE-26-4471 Muster AG» "
                                      f"(höchstens {dd.NAME_MAX} Zeichen)."),
    source: str = Form("file", description="Woher die Datei kommt: " + ", ".join(
        f"'{k}' ({v})" for k, v in dd.SOURCES.items()) + "."),
    refs: str = Form("[]", description=(
        "Die Datensätze, an denen das Dokument hängt: Liste [{\"object_id\": Objektnummer}] (in der "
        "Form als JSON-Text, im Vorschlag als Liste). Gibt es ihn noch nicht: leer lassen, "
        "die Person wählt ihn im Entwurf.")),
    target: str = Form("", description="Ein Pflichtfeld, das die Freigabe gleich setzt – als "
                                       "JSON wie bei POST …/documents/{object_id}/field."),
    text: str = Form("", description="Der gelesene Text – im Vorschlag weglassen, der Entwurf "
                                     "liest die Datei selbst."),
    keywords: str = Form("", description="Stichworte aus dem Lesen – im Vorschlag weglassen."),
    facts: str = Form("", description="Die gelesenen Angaben als JSON-Objekt – im Vorschlag "
                                      "weglassen."),
    origin: str = Form("", description="Der Anhang einer Mail, aus dem die Datei kommt: "
                                       "{\"message\": id, \"index\": n} (JSON-Text)."),
    viewers: str = Form("", description="Das Schloss: Objektnummern der Personen, die es sehen dürfen (JSON-Text); leer = offen, bzw. wie die Mail, aus der sie kommt; null = ausdrücklich offen."),
    replaces: Optional[int] = Form(None, description=(
        "Objektnummer eines Dokuments, das dieses ablöst – etwa der Scan, auf dem alle von Hand "
        "unterschrieben haben: es übernimmt dessen Referenzen und Schloss, das alte hängt danach "
        "an ihm.")),
    translates: Optional[int] = Form(None, description=(
        "Objektnummer des Originals, das dieses Dokument übersetzt: es hängt danach an ihm und ist nie offener als das "
        "Original.")),
    valid_until: Optional[date] = Form(None, description=(
        "Gültig bis: der letzte Tag, an dem es gilt (JJJJ-MM-TT), etwa bei Ausweis, Zeugnis, Versicherungsnachweis oder Vignette; "
        "an einem Stück, einer Person oder einer Firma erinnert das ERP davor. Leer = ohne Ende.")),
    db: Session = DB, user: UserProfile = Depends(require_employee),
):
    """►►► **Freigeben.** ◄◄◄ ``refs`` ist eine JSON-Liste ``[{"object_id": …}]`` (ganze
    Datensätze); ``target`` ein Pflichtfeld, das in derselben Transaktion gesetzt wird.
    ``text``/``keywords``/``facts`` kommen aus dem Vorschlag – gelesen wird nicht zweimal.
    ``origin`` ``{"message": …, "index": …}``: der Anhang einer Mail, aus dem die Datei kam.
    ``viewers`` das Schloss als JSON-Liste von Objektnummern (``[]`` = nur ich; leer = offen) –
    ohne Angabe erbt die Datei aus einer abgeschlossenen oder persönlichen Mail deren Schloss, ``null`` = ausdrücklich
    offen. ``replaces`` die
    Nummer eines Dokuments, das dieses ablöst (``documents.replace``, in derselben Anfrage)."""
    wanted = _json(refs, "refs", lambda v: [docs.RefIn(object_id=int(r["object_id"])) for r in v or []]) or []
    aim = _json(target, "target", lambda v: TargetIn(**v))
    came = _json(origin, "origin", lambda v: (int(v["message"]), int(v["index"])) if v else None)
    lock_ids = _json(viewers, "viewers", lambda v: None if v is None else [int(x) for x in v])
    said = _json(facts, "facts", lambda v: v)
    if aim is not None and aim.field not in fields.HANDLERS:
        raise Invalid(f"Das Feld «{aim.field}» setzt man hier nicht.", field="target.field")
    if came is not None:
        mail = communication.readable(db, came[0], user)
        if not viewers.strip():
            lock_ids = mail.personal if mail.personal is not None else mail.viewers
    source_of = docs.readable(db, translates, user) if translates is not None else None
    if source_of is not None:
        translating.assert_original(source_of)
        wanted = [*wanted, docs.RefIn(object_id=source_of.object_id)]
        said = {**(said or {}), translating.ORIGINAL: source_of.object_id}
        lock_ids = translating.locked(db, source_of, lock_ids, user)
    raw, mime, filename = _upload(files)
    doc, existed = docs.file(db, raw=raw, filename=filename, mime=mime, art=art, name=name,
                             source=source, refs=wanted, actor=user, text=text or None,
                             keywords=keywords or None, facts=said,
                             viewers=lock_ids)
    if existed and not access.may(user, docs.refs_of(db, [doc.id])[doc.id], viewers=doc.viewers):
        raise Conflict("Diese Datei gibt es schon als Dokument – du darfst es nicht sehen.")
    if existed and wanted:
        docs.add_refs(db, doc, wanted)
    if aim is not None:
        fields.apply(db, actor=user, doc=doc, object_id=aim.object_id, part=aim.part,
                     field=aim.field, extra=aim.extra)
    if came is not None:
        communication.note_origin(db, doc.object_id, *came)
    # Gab es die Datei schon, behält sie ihr Datum – gefüllt wird nur, was fehlte.
    if valid_until is not None and (not existed or doc.valid_until is None):
        docs.set_valid_until(db, doc, valid_until)
    if replaces is not None:
        docs.replace(db, doc, replaces, user)
    db.flush()
    return FiledOut(document=detail(db, doc, user), existed=existed)


@router.post("/read", response_model=ProposalOut)
def read_draft(
    files: list[UploadFile] = File(..., description="Die Datei – mehrere gescannte Seiten werden ein PDF."),
    sender: Optional[int] = Form(None, description="Objektnummer der Person, von der die Datei kam."),
    hint: str = Form("", description="Die Anforderung, aus der man kam (sie geht der Zuordnung vor)."),
    db: Session = DB, user: UserProfile = Depends(require_employee),
):
    """►►► **Einen Entwurf lesen – ohne ihn zu speichern.** ◄◄◄ Die KI schlägt Art, Name und
    Referenz vor; ohne KI kommt ein leerer Vorschlag (Absender als Referenz, wenn bekannt)."""
    raw, mime, filename = _upload(files)
    p = reading.propose(db, raw=raw, mime=file_text.sniff(raw, mime), actor=user,
                        sender_object_id=sender, hint=hint or None)
    db.flush()
    if not p.read and not mime.startswith("image/"):        # «IMG_1234» sagt nichts, «Offerte Müller» schon
        p.name = docs.name_of(filename)
    return ProposalOut(art=p.art, name=p.name, text=p.text, keywords=p.keywords, facts=p.facts,
                       refs=[ProposedRef(**r.__dict__) for r in p.refs], why=p.why, read=p.read,
                       ai=ai.ready(), ai_problem="" if p.read else p.problem or ai.problem(),
                       values=p.values, requirement=p.requirement, valid_until=p.valid_until)


def _model(raw: bytes) -> ModelOut:
    if not step.is_step(raw):
        raise Invalid("Das ist kein 3D-Modell (STEP).", field="files")
    m = step.parse(raw.decode("utf-8", "replace"))

    def out(d: step.Dim) -> ModelDim:
        return ModelDim(id=d.id, kind=d.kind, label=step.label(d) if d.value is not None else d.kind,
                        value=d.value, lo=d.lo, hi=d.hi, lines=d.lines, tris=d.tris)
    return ModelOut(product=m.product, parts=m.parts, dims=[out(d) for d in m.dims],
                    marks=[out(d) for d in m.marks])


@router.post("/model", response_model=ModelOut)
def model_of_draft(files: list[UploadFile] = File(..., description="Die STEP-Datei (AP242) des Entwurfs – eine Datei."),
                   user: UserProfile = Depends(require_employee)):
    """**Ein 3D-Modell im Entwurf lesen** – Masse und ihre Grafik, ohne etwas zu speichern."""
    return _model(_upload(files)[0])


@router.get("/{object_id}/model", response_model=ModelOut)
def model_of(object_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """►►► **Was das ERP aus einem 3D-Modell liest** (``domain/step``): Masse mit fester
    Kennung, Toleranz und Grafik – für den Betrachter und die Wahl der Prüfpunkte. ◄◄◄"""
    doc = docs.readable(db, object_id, user)
    return _model(docs.raw_of(db, doc) or b"")


@router.get("/requirements", response_model=list[RequirementOut])
def open_requirements(db: Session = DB, user: UserProfile = Depends(require_employee)):
    """Worauf Module warten (``services/requirements``) – je Anforderung ein Satz."""
    return [RequirementOut(key=r.key, label=r.label, sentence=r.sentence, fields=list(r.fields),
                           object_id=r.object_id, part=r.part, field=r.field)
            for r in reqs.open_for(db, user)]


@router.post("/compose", response_model=ComposeOut, openapi_extra={"x-draft": True})
def compose(data: ComposeIn, db: Session = DB,
            user: UserProfile = Depends(require_employee)):
    """**Ein Papier verfassen** – eine Runde im Gespräch mit der KI, oder ohne Gespräch ein fertiges
    Papier (``current``) nur setzen; gespeichert wird nichts, als Vorschlag öffnet es den
    Dokument-Entwurf, wo die Person prüft und freigibt (``services/composing``)."""
    if not data.turns and data.current is None and data.translate is None:
        raise Invalid("Ohne Gespräch braucht es das fertige Papier in «current».", field="current")
    # Referenz und Schloss gehören dem Entwurf – geprüft wie beim Freigeben, gespeichert erst dort.
    docs.check_refs(db, [docs.RefIn(object_id=i) for i in data.refs], field="refs")
    lock.clean(db, data.viewers, user.object_id)
    if sum(x is not None for x in (data.contract, data.reference, data.machine, data.translate)) > 1:
        raise Invalid("Nur eine Vorgabe: Arbeitsvertrag, Arbeitszeugnis, ein Papier für eine Maschine oder eine Übersetzung.",
                      field="reference")
    if data.translate is not None:
        return _translation(db, user, data)
    # Das Feld «Unterschreiben» ist der Meister; ohne Feld (ein Vorschlag) die Nummern im Papier.
    chosen = (composing.chosen(db, data.signers, field="signers") if data.signers is not None
              else composing.chosen(db, [s.object_id for s in data.current.signers] if data.current else [],
                                    field="current"))
    about = [*chosen, *(u for i in data.refs if (u := people.by_object_id(db, i)) is not None)] if data.turns else []
    lang = composing.language_for(data.language, about, german=data.contract is not None or data.reference is not None)
    if not data.turns:
        paper = data.current
        composing.assert_title(paper, field="current.title")
    else:
        machine = (conformity.draft(db, user, pieces.get(db, data.machine.piece), data.machine.kind)
                   if data.machine is not None else None)
        facts = (composing.employment_facts(db, user, data.contract) if data.contract is not None
                 else composing.reference_facts(db, user, data.reference.person, data.reference.sort)
                 if data.reference is not None else None)
        paper = composing.compose(db, actor=user, turns=[composing.Turn(**t.model_dump()) for t in data.turns],
                                  current=data.current, chosen=chosen, facts=facts, machine=machine, lang=lang)
    db.flush()
    if paper is None:
        return _no_paper(db, data.language or lang)
    signers = composing.who_signs(paper, chosen)
    # Schreibt die KI keinen Titel, sagt die Antwort es – die Person nennt ihn in der nächsten Runde.
    missing = composing.title_problem(paper) if data.turns else None
    return ComposeOut(reply=" ".join(x for x in (paper.reply, missing) if x), paper=paper.model_dump(),
                      art=paper.art, name=paper.name, html=composing.render(db, paper, signers, lang), language=lang,
                      signers=[SignerOut(**x) for x in signers])


def _no_paper(db: Session, lang: str) -> ComposeOut:
    return ComposeOut(ai=ai.available(db), language=lang, reply=ai.problem() or (
        "Gerade kann ich nicht schreiben – versuchen Sie es gleich noch einmal."))


def _translation(db: Session, user: UserProfile, data: ComposeIn) -> ComposeOut:
    """**Eine Übersetzung** (``services/translating``): der Text aus dem Original, der Satz mit seiner Nummer zuoberst, kein
    Unterschriftsblock – und was beim Nachzählen abweicht."""
    doc = docs.readable(db, data.translate, user)
    lang = translating.assert_translate(doc, data.language)
    source, paper = translating.original(db, doc), data.current
    if data.turns or paper is None:
        paper = translating.translate(db, actor=user, source=source, lang=lang, current=data.current,
                                      turns=[composing.Turn(**t.model_dump()) for t in data.turns])
        db.flush()
    if paper is None:
        return _no_paper(db, lang)
    return ComposeOut(reply=" ".join(x for x in (paper.reply, composing.title_problem(paper)) if x), paper=paper.model_dump(),
                      art=paper.art, name=paper.name, language=lang, differences=translating.differences(source, paper),
                      html=composing.render(db, paper, [], lang, translating.note(doc, lang)))


@router.post("/template", response_model=DocumentDetail)
def from_template(data: TemplateIn, db: Session = DB,
                  user: UserProfile = Depends(require_employee)):
    """**«Aus Vorlage»** – AGB oder Datenschutz einer eigenen Gesellschaft aus der Vorlage
    (``legal.from_template``); nur der Admin. Ein Mensch entscheidet, nie der Start."""
    policy.require(user, "company.legal")
    company = sites.require_own(db, data.company)
    doc = legal.from_template(db, company, data.kind, user)
    db.flush()
    return detail(db, doc, user)


@router.post("/{object_id}/viewers", response_model=DocumentDetail)
def set_viewers(object_id: int, data: ViewersIn, db: Session = DB,
                user: UserProfile = Depends(require_employee)):
    """**Das Schloss ändern** – wer das Dokument sehen darf (``null`` = offen); nur wer es
    freigegeben hat, und der Admin (``services/viewers``)."""
    doc = docs.readable(db, object_id, user)
    docs.hold(db, [doc.object_id])
    if data.viewers is not None and (
            why := conformity.lock_problem(db, doc) or step_documents.lock_problem(db, doc)
            or articles.lock_problem(db, doc)) is not None:
        raise Invalid(why, field="viewers")
    lock.change(db, doc, data.viewers, user)
    db.flush()
    return detail(db, doc, user)


@router.post("/{object_id}/handed", response_model=DocumentDetail)
def hand_over(object_id: int, db: Session = DB, user: UserProfile = Depends(require_employee)):
    """**«Von Hand übergeben»** – eine Offerte oder Rechnung, die ohne Mail zur Partei kam (gedruckt, per Post); danach
    ist «Senden» keine Aufgabe mehr. Nur wer Papiere des Geldes stellt («Büro» oder der Admin)."""
    doc = docs.readable(db, object_id, user)
    unsent.hand_over(db, user, doc)
    return detail(db, doc, user)


@router.post("/{object_id}/valid-until", response_model=DocumentDetail)
def set_valid_until(object_id: int, data: ValidUntilIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """**«Gültig bis» setzen** – etwa am Nachweis einer Fähigkeit (Schweisszeugnis); leer = ohne Ende. Dazu, wie viele Tage
    vorher daran erinnert wird (``lead_days``); was nicht genannt ist, bleibt."""
    doc = docs.readable(db, object_id, user)
    if "lead_days" in data.model_fields_set:
        docs.set_lead(db, doc, data.lead_days)
    if "valid_until" in data.model_fields_set or "lead_days" not in data.model_fields_set:
        docs.set_valid_until(db, doc, data.valid_until)
    return detail(db, doc, user)


@router.post("/{object_id}/field", response_model=FieldOut)
def set_field(object_id: int, data: TargetIn, db: Session = DB,
              user: UserProfile = Depends(require_employee)):
    """Ein schon freigegebenes Dokument in ein Pflichtfeld – ändern, nie leeren. Wartet das
    Modul darauf, liest die KI die Felder ab wie bei einem neuen (`reading.values_for`)."""
    doc = docs.readable(db, object_id, user)
    values, why = reading.values_for(db, doc, field=data.field, part=data.part, actor=user)
    fields.apply(db, actor=user, doc=doc, object_id=data.object_id, part=data.part,
                 field=data.field, extra=data.extra)
    db.flush()
    return FieldOut(**detail(db, doc, user).model_dump(), values=values, why=why)


@router.get("/{object_id}/pages/{page}", response_model=PageOut)
def page_of(object_id: int, page: int, db: Session = DB,
            user: UserProfile = Depends(require_employee)):
    """**Eine Seite eines Dokuments ganz als Text** (PDF: Seite 1 … Seitenzahl; anderes: der ganze
    Text als Seite 1). Gelesen aus dem gespeicherten Text – fehlt die Seite noch, liest die KI sie
    jetzt (ein Scan) und speichert sie (``pages.page_text``)."""
    doc = docs.readable(db, object_id, user)
    if doc.deleted_at is not None:
        raise Invalid(f"Dokument {object_id} ist gelöscht – seine Datei ist weg.")
    of, note, said = pages.page_text(db, doc, page)
    return PageOut(page=page, pages=of, note=note, text=said)


@router.post("/{object_id}/read", response_model=DocumentDetail)
def read_later(object_id: int, db: Session = DB,
               user: UserProfile = Depends(require_employee)):
    """**Das Lesen nachholen** – für ein Dokument, das ohne KI freigegeben wurde. Schreibt nur
    Text, Stichworte und Angaben; Art, Name und Referenz bleiben, wie der Mensch sie setzte."""
    doc = docs.readable(db, object_id, user)
    if not docs.unread(doc):
        return detail(db, doc, user)
    raw = docs.raw_of(db, doc)
    p = reading.propose(db, raw=raw, mime=doc.mime, actor=user)
    if p.read:
        # ``""`` statt ``None``: auch ein Lesen ohne Text ist ein Lesen (``docs.unread``).
        doc.text, doc.keywords, doc.facts = p.text, p.keywords or None, p.facts or None
    db.flush()
    return detail(db, doc, user)


@router.post("/{object_id}/refs", response_model=DocumentDetail)
def add_ref(object_id: int, data: RefIn, db: Session = DB,
            user: UserProfile = Depends(require_employee)):
    """Ein Dokument an einen weiteren Datensatz hängen (Referenz setzen)."""
    doc = docs.readable(db, object_id, user)
    docs.attach(db, doc, data.object_id)
    db.flush()
    return detail(db, doc, user)


@router.delete("/{object_id}/refs/{ref_id}", response_model=DocumentDetail)
def remove_ref(object_id: int, ref_id: int, db: Session = DB,
               user: UserProfile = Depends(require_employee)):
    """Ein Dokument von einem Datensatz lösen (Referenz entfernen) – ein Pflichtfeld nie."""
    doc = docs.readable(db, object_id, user)
    docs.detach(db, doc, ref_id)
    db.flush()
    return detail(db, doc, user)


@router.post("/{object_id}/delete", response_model=DocumentDetail)
def delete_document(object_id: int, data: DeleteIn, db: Session = DB,
                    user: UserProfile = Depends(require_employee)):
    """Ein Dokument löschen, mit Grund – nur, was nirgends mehr hängt."""
    doc = docs.readable(db, object_id, user)
    docs.delete(db, doc, data.reason, user)
    db.flush()
    return detail(db, doc, user)


# Zuletzt: «/{object_id}» fängt sonst «/requirements» ab.
@router.get("/{object_id}", response_model=DocumentDetail)
def get_document(object_id: int, db: Session = DB,
                 user: UserProfile = Depends(require_employee)):
    """Ein Dokument lesen – **wer welches Dokument geöffnet hat, steht im Log**
    (``document.read``)."""
    doc = docs.readable(db, object_id, user)
    out = detail(db, doc, user)
    log.event(db, "document.read", doc.object_id)
    db.flush()
    return out
