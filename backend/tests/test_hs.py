"""T3 Nr. 30: die Zolltarifnummer hat EINE Form – «8306.29» –, wie immer sie getippt wird
(Fehlerform: «830629» steht so auf dem Papier)."""
import pytest

from app.domain import hs


@pytest.mark.parametrize("raw,shown", [("830629", "8306.29"), ("8306.29", "8306.29"),
                                       ("8306 2900", "8306.2900"), ("", None)])
def test_one_form_however_it_is_typed(raw, shown):
    assert hs.problem(raw) is None and hs.tidy(raw) == shown

