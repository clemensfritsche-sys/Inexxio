"""Der Verkauf am Artikel und die Spannen der Website (``services/sales``; Produkte, Stufe 1)."""

from typing import Optional

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.auth import require_employee
from ..core.database import DB
from ..models import Article, ArticleSale, UserProfile
from ..schemas.sales import ArticleSaleIn, ArticleSaleOut, PublicPrices, PublicSpan, SalePlace
from ..services import articles, sales

router = APIRouter(prefix="/api/v1/erp", tags=["articles"])
public_router = APIRouter(prefix="/api/v1/public", tags=["website"])


def _view(db: Session, found: Article, row: Optional[ArticleSale]) -> ArticleSaleOut:
    return ArticleSaleOut(
        place=row.place if row else None, price_from=row.price_from if row else None,
        price_to=row.price_to if row else None, problem=sales.public_problem(db, found, row),
        places=[SalePlace(key=k, label=w) for k, w in sales.places().items()])


@router.get("/articles/{object_id}/sale", response_model=ArticleSaleOut)
def get_sale(object_id: int, db: Session = DB, viewer: UserProfile = Depends(require_employee)):
    """Der Verkauf eines Artikels: sein Platz auf der Website, die Preisspanne und ob die Website sie zeigt."""
    found = articles.get(db, object_id)
    return _view(db, found, sales.of(db, found))


@router.patch("/articles/{object_id}/sale", response_model=ArticleSaleOut)
def update_sale(object_id: int, body: ArticleSaleIn, db: Session = DB,
                actor: UserProfile = Depends(require_employee)):
    """Platz auf der Website und Preisspanne eines Artikels setzen – gilt sofort auf der öffentlichen Website."""
    found = articles.get(db, object_id)
    return _view(db, found, sales.update(db, found, body.model_dump(exclude_unset=True)))


@public_router.get("/prices", response_model=PublicPrices, dependencies=[public("web")])
def public_prices(response: Response, db: Session = DB):
    """Die Preisspannen der Website – für alle gleich, darum kurz zwischengespeichert."""
    response.headers["Cache-Control"] = "public, max-age=60, s-maxage=300"
    return PublicPrices(prices={k: PublicSpan(low=s.low, high=s.high) for k, s in sales.spans(db).items()})
