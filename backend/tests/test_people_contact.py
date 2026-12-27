"""Telefon und Anmelde-E-Mail einer Person – die Regeln aus ``services/people``."""

from types import SimpleNamespace

from app.services import people


def _person(country=None, email="alt@beispiel.ch", pid=1):
    addresses = [SimpleNamespace(country=country)] if country else []
    return SimpleNamespace(id=pid, email=email, addresses=addresses, is_active=True)


def test_a_phone_is_written_the_way_one_reads_it():
    assert people.tidy_phone(_person("CH"), "079 000 00 00") == "+41 79 000 00 00"
    assert people.tidy_phone(_person(), "+41790000000") == "+41 79 000 00 00"
    assert people.tidy_phone(_person(), "0041 79 000 00 00") == "+41 79 000 00 00"
    # Ohne Anschrift gilt die Schweiz; ohne feste Gruppierung steht die Nummer international am Stück.
    assert people.tidy_phone(_person(), "079  000 00 00") == "+41 79 000 00 00"
    assert people.tidy_phone(_person("DE"), "0171  1234567") == "+49 171 1234567"


def test_every_phone_everywhere_is_international():
    """►►► **Jede Nummer international** – wo sie eingetippt wird und wo sie steht (`phone.tidy`). ◄◄◄
    Bug-Form: eine Landesnummer («052 …») blieb national stehen – im Ausland nicht wählbar."""
    from app.services import address, phone
    assert phone.tidy("052 378 22 47") == "+41 52 378 22 47"
    for typed in ("0800 868 086", "+41 80 086 80 86"):   # Servicenummer: dreistellige Kennzahl, auch die alte Form
        assert phone.tidy(typed) == "+41 800 86 80 86"
    assert phone.tidy("0848000000") == "+41 848 00 00 00"
    assert phone.tidy("0900000000") == "+41 900 00 00 00"
    assert phone.tidy("+423 2345678") == "+423 234 56 78"
    assert phone.tidy("0043 1 2345678") == "+43 1 2345678"
    assert phone.tidy("  ") is None
    assert phone.tidy("intern 12") == "intern 12", "was keine Nummer ist, bleibt"
    assert address.make(city="Vaduz", country="LI", phone="2345678") ["phone"] == "2345678"
    assert address.make(city="Wil", country="CH", phone="071 123 45 67")["phone"] == "+41 71 123 45 67"


def test_the_login_email_changes_only_to_a_free_address(monkeypatch):
    me = _person()
    other = _person(email="belegt@beispiel.ch", pid=2)
    monkeypatch.setattr(people, "by_email", lambda db, e: other if e == other.email else None)
    assert people.email_problem(None, me, "Neu@Beispiel.ch ") is None
    assert "keine E-Mail-Adresse" in people.email_problem(None, me, "neu-beispiel")
    assert "bereits Ihre" in people.email_problem(None, me, "ALT@beispiel.ch")
    assert "«belegt@beispiel.ch»" in people.email_problem(None, me, "belegt@beispiel.ch")
