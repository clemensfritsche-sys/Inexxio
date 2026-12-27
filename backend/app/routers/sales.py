"""Der Verkauf am Artikel und die Spannen der Website (``services/sales``; Produkte, Stufe 1)."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.auth import require_employee
from ..core.database import DB
from ..domain import parcel
from ..models import Article, ArticleSale, Attachment, UserProfile
from ..schemas.sales import (ArticleSaleIn, ArticleSaleOut, PublicPart, PublicParts, PublicPicture, PublicPrices, PublicSpan,
                             SalePlace, Wordings)
from ..services import articles, attachments, documents, inquiry, sales, shop

router = APIRouter(prefix="/api/v1/erp", tags=["articles"])
public_router = APIRouter(prefix="/api/v1/public", tags=["website"])


def _view(db: Session, found: Article, row: Optional[ArticleSale]) -> ArticleSaleOut:
    pictures = {view: doc.object_id if (doc := sales.picture_of(db, found, view)) else None for view in sales.VIEWS}
    said = row.translations if row and set(row.translations or {}) == set(sales.LANGS) else None
    return ArticleSaleOut(
        place=row.place if row else None, price_from=row.price_from if row else None,
        price_to=row.price_to if row else None, sentence=row.sentence if row else None, fits=row.fits if row else None,
        **{k: getattr(row, k, None) for k in ("weight_kg", "length_cm", "width_cm", "height_cm", "price_eur")},
        manual=guide.object_id if (guide := documents.field_document(db, found.object_id, "device.manual")) else None,
        eur_suggestion=sales.net_eur(db, row), model=attachments.public_url(db.get(Attachment, row.model_file_id)) if row and row.model_file_id else None,
        shipped_as=(parcel.WORDS.get(parcel.kind(size), "Nur abholen") if (size := shop.size_of(row) if row else None) else None),
        direct_problem=shop.part_problem(db, found, row), free=len(shop.free(db, found.object_id)),
        pictures=pictures, translations=Wordings.model_validate(said) if said else None,
        translated=sales.translated(db, found, row), problem=sales.public_problem(db, found, row),
        waiting_for=sales.waiting_for(db, row),
        places=[SalePlace(key=k, label=w, shelf=k in sales.shelves()) for k, w in sales.places().items()])


@router.get("/articles/{object_id}/sale", response_model=ArticleSaleOut)
def get_sale(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Der Verkauf eines Artikels: sein Platz auf der Website, die Preisspanne und ob die Website sie zeigt."""
    found = articles.get(db, object_id)
    return _view(db, found, sales.of(db, found))


@router.patch("/articles/{object_id}/sale", response_model=ArticleSaleOut)
def update_sale(object_id: int, body: ArticleSaleIn, db: Session = DB,
                actor: UserProfile = Depends(require_employee)):
    """Platz auf der Website und Preis eines Artikels setzen, bei einem Teil auch Satz, «Passt zu», Gewicht und Masse – gilt gleich
    danach auf der öffentlichen Website."""
    found = articles.get(db, object_id)
    return _view(db, found, sales.update(db, found, body.model_dump(exclude_unset=True)))


@router.post("/articles/{object_id}/sale/suggestion", response_model=Wordings)
def suggest_translations(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Name und Satz eines Teils von der KI übersetzen lassen – ein Vorschlag, gespeichert wird nichts."""
    return sales.suggest(db, articles.get(db, object_id), actor)


@router.put("/articles/{object_id}/sale/translations", response_model=ArticleSaleOut)
def set_translations(object_id: int, body: Wordings, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Die Übersetzungen eines Teils übernehmen – sie gelten, bis sich Name oder Satz auf Deutsch ändern."""
    found = articles.get(db, object_id)
    return _view(db, found, sales.set_translations(db, found, body.model_dump()))


@router.put("/articles/{object_id}/sale/model", response_model=ArticleSaleOut)
def set_model(object_id: int, file: UploadFile = File(..., description="Das grobe 3D-Modell (GLB, höchstens 1.5 MB)."),
              db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Das grobe 3D-Modell eines Artikels auf Website und Geräteseite zeigen – das ERP rechnet es aus dem STEP."""
    found = articles.get(db, object_id)
    return _view(db, found, sales.set_model(db, found, file.file.read(sales.MODEL_MAX + 1)))


@router.delete("/articles/{object_id}/sale/model", response_model=ArticleSaleOut)
def drop_model(object_id: int, db: Session = DB, actor: UserProfile = Depends(require_employee)):
    """Das 3D-Modell eines Artikels von Website und Geräteseite nehmen."""
    found = articles.get(db, object_id)
    return _view(db, found, sales.drop_model(db, found))


#: So lange liegt eine öffentliche Antwort im Zwischenspeicher des Hostings (dieselbe Zeile in ``firebase.json``).
_SHORT = "public, max-age=60, s-maxage=300"


@public_router.get("/prices", response_model=PublicPrices, dependencies=[public("web")])
def public_prices(response: Response, db: Session = DB):
    """Die Preisspannen der Website – für alle gleich, darum kurz zwischengespeichert."""
    response.headers["Cache-Control"] = _SHORT
    return PublicPrices(prices={k: PublicSpan(low=s.low, high=s.high) for k, s in sales.spans(db).items()})


@public_router.get("/parts", response_model=PublicParts, dependencies=[public("web")])
def public_parts(response: Response, lang: str = "de", db: Session = DB):
    """Die Teile der Website in einer Sprache – aus dieser Liste entstehen Katalog und Produktseite."""
    response.headers["Cache-Control"] = _SHORT
    return PublicParts(parts=[
        PublicPart(**{**p._asdict(), "pictures": [PublicPicture(view=v, url=u) for v, u in p.pictures]})
        for p in sales.parts(db, inquiry.lang_of(lang))])


@public_router.get("/parts/{number}/model-{mark}.glb", dependencies=[public("web")], response_class=Response,
                   responses={200: {"content": {sales.MODEL_MIME: {}}}})
def public_model(number: int, mark: str, db: Session = DB):
    """Das grobe 3D-Modell eines Teils – nur, solange das Teil auf der Website steht."""
    return Response(sales.model(db, number), media_type=sales.MODEL_MIME, headers={"Cache-Control": "public, max-age=86400"})


@public_router.get("/parts/{number}/{view}-{width}-{mark}.jpg", dependencies=[public("web")], response_class=Response,
                   responses={200: {"content": {"image/jpeg": {}}}})
def public_picture(number: int, view: str, width: int, mark: str, db: Session = DB):
    """Ein Bild eines Teils – nur, solange das Teil auf der Website steht. ``mark`` wechselt mit der Datei."""
    return Response(sales.picture(db, number, view, width), media_type="image/jpeg",
                    headers={"Cache-Control": "public, max-age=86400"})
