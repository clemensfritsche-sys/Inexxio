"""Gebiets-/Multi-Gesellschaften-Aufteilung – DB-freie Wächter (ADR 006).

Die DB-abhängige Auflösung (``sites.company_for_country``/``set_territory``/``territory_map``)
wird gegen echtes Postgres verifiziert (nicht in CI – dort kein Postgres); hier stehen die
reinen Invarianten der Stammdaten und die eine Regel der Gebiete (``sites.Owners``)."""



def test_regions_are_a_fixed_nonempty_set():
    from app.services import geography

    assert len(geography.REGIONS) >= 5
    assert len(geography.REGION_CODES) == len(set(geography.REGION_CODES))   # eindeutig
    for r in geography.REGIONS:
        assert {"code", "label", "pos"} <= set(r)
        assert isinstance(r["pos"], list) and len(r["pos"]) == 2


def test_every_country_maps_to_a_valid_region_exactly_once():
    """Totalität-Basis: jedes gelistete Land liegt in genau EINER gültigen Region – kein Land
    in zwei Regionen, keine verwaiste Region-Referenz."""
    from app.services import geography

    seen: dict[str, str] = {}
    for region, countries in geography._BY_REGION.items():
        assert region in geography.REGION_CODES, f"{region} ist keine gültige Region"
        for cc in countries:
            assert len(cc) == 2 and cc.isupper(), f"{cc} ist kein ISO-2-Code"
            assert cc not in seen, f"{cc} ist doppelt ({seen.get(cc)} + {region})"
            seen[cc] = region


def test_region_of_country_is_tolerant():
    from app.services import geography

    assert geography.region_of_country("US") == "NAM"
    assert geography.region_of_country("us") == "NAM"      # Grossschreibung egal
    assert geography.region_of_country("DE") == "EUR"
    assert geography.region_of_country("CH") == "EUR"
    assert geography.region_of_country("JP") == "ASIA"
    assert geography.region_of_country("BR") == "LATAM"
    # Unbekannt/leer → None (der Aufrufer macht daraus den Betreiber-Fallback).
    assert geography.region_of_country("XX") is None
    assert geography.region_of_country("") is None
    assert geography.region_of_country(None) is None
    # Kernmärkte abgedeckt.
    for cc in ("US", "CA", "MX", "BR", "AR", "DE", "FR", "GB", "CH", "IT", "ES", "CN", "JP",
               "IN", "AU", "AE", "ZA"):
        assert geography.region_of_country(cc) in geography.REGION_CODES


def _owners(**claims):
    """Gebiete ohne Datenbank: ``owners`` liest nur die Abweichungen und den Betreiber."""
    from types import SimpleNamespace
    from app.services import sites

    op = SimpleNamespace(id=1, object_id=100)
    return sites.Owners(claims={k: SimpleNamespace(id=v, object_id=v * 100)
                                for k, v in claims.items()}, operator=op)


def test_the_operator_owns_everything_not_claimed():
    """Ohne Anspruch gehört jede Region und jedes Land dem Betreiber – auch ein unbekanntes
    Land und gar keins (nie eine willkürliche ``.first()``)."""
    found = _owners()
    for area in ("EUR", "CH", "XX", "", None):
        assert found.of(area).object_id == 100, area


# ─── Ausnahmen je Land: Land ≻ Region ≻ Betreiber ────────────────────────────────

def test_an_area_is_a_region_or_a_country_and_never_both():
    """Der Gebiets-Code ist EINE Spalte für Region ODER Land – der Unterschied ist aus der
    **Form** abgeleitet (ISO-2 = 2 Zeichen, Regions-Code ≥ 3). Kollisionsfrei per
    Konstruktion: kein Regions-Code darf zweistellig sein."""
    from app.services import geography

    for code in geography.REGION_CODES:
        assert len(code) >= 3, f"Regions-Code {code} kollidiert mit ISO-2"
        assert not geography.is_country_code(code)
    for cc in ("CH", "li", "US"):
        assert geography.is_country_code(cc)

    # normalize_area akzeptiert beides – und NUR Bekanntes (kein Anspruch auf ein Gebiet,
    # das es gar nicht gibt).
    assert geography.normalize_area("eur") == "EUR"
    assert geography.normalize_area("li") == "LI"
    assert geography.normalize_area("XX") is None
    assert geography.normalize_area("") is None
    assert geography.normalize_area(None) is None


def test_country_beats_region_in_the_resolution():
    """**Land ≻ Region ≻ Betreiber** – EINE Regel (``sites.Owners``). Bug-Form: die Region
    wird vor dem Land gefragt, dann wäre eine Ausnahme wirkungslos."""
    from app.services import geography

    region = geography.region_of_country("LI")
    found = _owners(**{region: 2, "LI": 3})
    assert found.of("LI").object_id == 300, "die Land-Ausnahme greift vor der Region"
    assert found.of("li").object_id == 300
    assert found.of(region).object_id == 200


def test_a_country_exception_falls_back_to_its_region_not_to_the_operator():
    """Ein Land ohne eigenen Anspruch gehört dem Besitzer **seiner Region** (nicht dem
    Betreiber) – deshalb ist genau das die Aufräum-Regel beim Zurücksetzen (``set_territory``
    löscht eine Zuweisung an diesen Besitzer, statt sie zu speichern)."""
    from app.services import geography

    region = geography.region_of_country("LI")
    found = _owners(**{region: 2, "LI": 3})
    assert found.fallback("LI").object_id == 200, "Land → Besitzer seiner Region"
    assert found.fallback(region).object_id == 100, "Region → Betreiber"


# ─── Slice 2: Seller of Record je Verkauf (eingefroren) + Beleg-/Absender-Identität ──
