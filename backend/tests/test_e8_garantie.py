"""Gewährleistung und Garantie (Expertenrunde 21.12.2026) – die Tabelle der gesetzlichen Frist, Fall für Fall.

Die Gegenprobe steckt in der Tabelle: jede Zeile, die anders rechnete (etwa privat 12), macht den Test rot."""

from datetime import date

import pytest

from app.core import clock
from app.domain import warranty as w


@pytest.mark.parametrize("private,used,terms,months", [
    (True, False, True, 24),    # Konsument, neu: nie unter 2 Jahre (OR 210 Abs. 4)
    (True, True, True, 12),     # Konsument, gebraucht: 1 Jahr nur mit Vereinbarung
    (True, True, False, 24),    # … ohne angenommene AGB das Gesetz
    (False, False, True, 12),   # Firma mit AGB Ziffer 10
    (False, True, True, 12),
    (False, False, False, 24),  # Firma ohne AGB: das Gesetz (OR 210 Abs. 1, 371 Abs. 1)
])
def test_legal_months_follow_law_and_terms(private, used, terms, months):
    assert w.legal_months(private, used, terms) == months


def test_dates_count_from_delivery_and_warranty_is_extra():
    """Ab Lieferung bzw. Abnahme; die Garantie ist ein eigenes Datum, ohne Garantie keines; Monatsende bleibt
    Monatsende."""
    assert w.legal_until(date(2027, 3, 15), True, False, True) == date(2029, 3, 15)
    assert clock.add_months(date(2027, 1, 31), 1) == date(2027, 2, 28)
    assert w.warranty_until(date(2027, 3, 15), None) is None
    assert w.warranty_until(date(2027, 3, 15), 36, extended=12) == date(2031, 3, 15)
