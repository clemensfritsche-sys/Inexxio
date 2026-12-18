"""**Das MWST-Soll** (Etappe E0): jeder Fall aus ``mwst_soll.json`` gegen den Kern.

Heute fährt ``alt.rechne`` den alten Beleg-Kern – grün heisst: die Tabelle stimmt mit dem, was
die alten Tests (``test_voucher_module``, ``test_zahlung_ablauf``) bewiesen. Ab E2 wird nur die
Zeile ``from tests.money_cases.alt import …`` gegen die Anbindung des neuen Kerns getauscht.

Ohne Datenbank: reine Funktionen.
"""

import json
from pathlib import Path

import pytest

from tests.money_cases.alt import NichtGebaut, rechne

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
