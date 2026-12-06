"""T3 Nr. 30: die Zolltarifnummer hat EINE Form – «8306.29» –, wie immer sie getippt wird
(Fehlerform: «830629» steht so auf dem Papier)."""
import pytest
from pydantic import ValidationError

from app.domain import hs
from app.schemas.article import ArticleCreate


@pytest.mark.parametrize("raw,shown", [("830629", "8306.29"), ("8306.29", "8306.29"),
                                       ("8306 2900", "8306.2900"), ("", None)])
def test_one_form_however_it_is_typed(raw, shown):
    assert hs.problem(raw) is None and hs.tidy(raw) == shown


def test_an_article_stores_the_one_form_and_refuses_what_is_none():
    assert ArticleCreate(name="X", hs_code="830629").hs_code == "8306.29"
    with pytest.raises(ValidationError, match="6 bis 8 Ziffern"):
        ArticleCreate(name="X", hs_code="12345")
