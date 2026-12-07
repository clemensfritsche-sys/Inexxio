

def test_every_company_country_is_known_by_its_name():
    """Ein Land aus der Wahl der Firma wird nie still zur Schweiz."""
    from app.domain import countries
    from app.services import address
    for c in countries.COMPANY_COUNTRIES:
        assert address.iso2(c.name) == c.iso2, c.name
