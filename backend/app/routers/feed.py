"""Die Produktliste für Google (``services/feed``) – das Hosting reicht ``/feeds/**`` hierher."""

from fastapi import APIRouter, Response
from sqlalchemy.orm import Session

from ..core.actor import public
from ..core.database import DB
from ..domain.errors import NotFound
from ..services import feed, inquiry

router = APIRouter(prefix="/feeds", tags=["website"])


@router.get("/google-{lang}.xml", dependencies=[public("web")], response_class=Response,
            responses={200: {"content": {"application/xml": {}}}})
def google_feed(lang: str, db: Session = DB):
    """Die direkt bestellbaren Teile für Google Shopping, je Sprache eine Liste."""
    if lang not in inquiry.LANGS:
        raise NotFound("Diese Liste gibt es nicht.")
    return Response(feed.google(db, lang), media_type="application/xml",
                    headers={"Cache-Control": "public, max-age=300, s-maxage=900", "X-Robots-Tag": "noindex"})
