"""**Das MWST-Soll** (Etappe E0): jeder Fall aus ``mwst_soll.json`` gegen den Kern.

Seit E2 fährt ``neu.rechne`` den Neubau (``domain/money``): Rechnung und Entgeltsminderung, seit E3
auch Saldo und Ausgleich (``money.balance``, Skonto je Satz über ``money.allocate``), seit E5a
Gutschrift, Storno und Mahnung; was noch nicht gebaut ist (Lieferantenrechnung), weiter die Bibliothek
(``alt.py``). Eine Etappe ändert die Tabelle nur, wo ihr Soll es sagt (E5a: ``mwst_soll.md``).

Ohne Datenbank: reine Funktionen.
"""

import json
from pathlib import Path

import pytest

from tests.money_cases.neu import NichtGebaut, rechne

FAELLE = json.loads((Path(__file__).parent / "mwst_soll.json").read_text("utf-8"))["faelle"]


def test_the_table_is_well_formed():
    ids = [f["id"] for f in FAELLE]
    assert len(ids) == len(set(ids)), "Jede Fall-Nummer einmal."
    for f in FAELLE:
        assert {"id", "titel", "art", "recht", "eingabe", "soll"} <= set(f), f["id"]


@pytest.mark.parametrize("fall", FAELLE, ids=[f["id"] for f in FAELLE])
def test_mwst_soll(fall):
    try:
        ist = rechne(fall)
    except NichtGebaut as e:
        pytest.xfail(str(e))
    assert ist == fall["soll"], f"{fall['id']} – {fall['titel']} ({fall['recht']})"
