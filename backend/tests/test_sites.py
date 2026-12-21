"""Mehrstandort/Mehr-Gesellschaften – die Regeln, die nicht auseinanderlaufen dürfen.

EIN gleichrangiger Datensatztyp «Unternehmen» (``company_settings``, Feed ``organization``).
Jede Zeile ist eine vollständige juristische Einheit; die Rolle «Betreiber der Website» wird
**abgeleitet** (ältestes Unternehmen), nicht markiert. Diese Tests sind DB-frei (Quellcode-/
Schema-Inspektion) – die CI hat kein Postgres; das Laufzeitverhalten prüfe ich separat gegen
echtes Postgres.
"""

import ast
import uuid
import inspect
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def _source(rel: str) -> str:
    return (APP / rel).read_text(encoding="utf-8")


def _code(fn) -> str:
    """Der **ausgeführte** Rumpf einer Funktion – ohne Docstring (der erklärt gerade, was
    der Code NICHT tut)."""
    tree = ast.parse(inspect.getsource(fn))
    node = tree.body[0]
    if ast.get_docstring(node):
        node.body = node.body[1:]
    return ast.unparse(node)


# ─── Die Auflösung ist EINE Stelle ───────────────────────────────────────────────

def test_nobody_resolves_the_company_by_hand_anymore():
    """Kein Modul darf «die Firma» noch selbst zusammensuchen.

    ``CompanySettings.id == 1`` (der Betreiber ist über das Alter definiert, nicht über
    einen Schlüsselwert) und ``query(CompanySettings).first()`` (willkürliche Zeile) sind
    beide unbrauchbar geworden. Erlaubt sind nur ``services/sites.py`` (dort steht die
    Regel) und ``services/locations.py`` (Batch-Labels über die Objektnummer)."""
    allowed = {"services/sites.py", "services/locations.py"}
    offenders = []
    for path in APP.rglob("*.py"):
        rel = path.relative_to(APP).as_posix()
        if rel in allowed:
            continue
        src = path.read_text(encoding="utf-8")
        code = "\n".join(
            line.split("#")[0] for line in src.splitlines() if not line.strip().startswith("#")
        )
        if "CompanySettings.id == 1" in code:
            offenders.append(f"{rel}: CompanySettings.id == 1")
        if "query(CompanySettings).first()" in code.replace(" ", ""):
            offenders.append(f"{rel}: query(CompanySettings).first()")
    assert not offenders, (
        "Diese Stellen wählen ein Unternehmen willkürlich statt über services/sites.py:\n  "
        + "\n  ".join(offenders)
    )


def test_operator_is_chosen_with_an_age_fallback():
    """Der Betreiber ist **wählbar** (``is_operator``), fällt aber tolerant auf das
    **älteste** Unternehmen zurück, falls (noch) keine Zeile markiert ist.

    Das frühere ``is_primary`` stellte eine Zeile über die anderen (Kaste) und war die
    Ursache eines Deploy-Ausfalls; es ist aus dem Modell entfernt. ``is_operator`` bedeutet
    NUR «vertritt die Website» – editierbar, genau eine. Der Alters-Fallback stellt sicher,
    dass eine ausstehende Migration nie zu «kein Betreiber» führt."""
    from app.services import sites
    from app.models import CompanySettings

    op_code = _code(sites.find_operator)
    assert "is_operator" in op_code, "find_operator liest die gewählte Gesellschaft"
    assert "order_by" in op_code and ".first()" in op_code, "…mit Alters-Fallback"
    # is_primary ist raus (Modell UND – nach Migration 091 – DB); is_operator ist gemappt.
    cols = CompanySettings.__table__.columns.keys()
    assert "is_operator" in cols and "is_primary" not in cols


def test_operator_is_editable_and_exactly_one(db):
    """Den Betreiber setzen nimmt ihn allen anderen ab – genau EINE trägt den Titel.

    Doppelt abgesichert: ``set_operator`` löscht die übrigen explizit UND der partielle
    Unique-Index (im Schema) liesse zwei ``true`` gar nicht zu."""
    from app.services import sites

    code = _code(sites.set_operator)
    assert "id != company.id" in code, "die übrigen Gesellschaften werden angefasst"
    assert "is_operator" in code and "False" in code, "…und entmarkiert"
    from sqlalchemy import text

    index = db.execute(text("SELECT indexdef FROM pg_indexes "
                            "WHERE indexname = 'uq_company_settings_operator'")).scalar()
    assert index and "UNIQUE" in index and "WHERE is_operator" in index, index


def test_currency_is_a_per_company_field_derived_from_country():
    """Die Funktionswährung hängt an JEDER Gesellschaft (auto aus dem Land, editierbar) –
    Grundlage für «ein Preis, überall in Landeswährung»."""
    from app.services.sites import ENTITY_FIELDS, currency_for_country

    assert "currency" in ENTITY_FIELDS
    assert currency_for_country("USA") == "USD"
    assert currency_for_country("Schweiz") == "CHF"
    assert currency_for_country("Deutschland") == "EUR"
    assert currency_for_country(None) == "CHF"      # unbekannt → Heimatwährung


def test_every_company_carries_its_own_legal_identity():
    """Kern der Kehrtwende: die US-Gesellschaft hat ihre EIGENE Rechtsidentität.

    Rechtsidentität, Anschrift, Währung und Bankverbindung müssen an JEDEM Datensatz
    editierbar sein (``sites.ENTITY_FIELDS``) – das frühere «nur der Hauptsitz trägt
    Identität» ist genau verkehrt und entfernt.

    Der Feldsatz ist seit Runde 21 **klein** (Testnotizen #307/#313/#314/#317–#321) – geprüft
    wird darum beides: dass die tragenden Angaben da sind UND dass die gestrichenen nicht
    zurückkommen. Ein Feld, das niemand auf einem Beleg, im Impressum oder in einer Regel
    nennt, ist kein Stammdatum, sondern Arbeit für jede weitere Gesellschaft."""
    from app.services.sites import ENTITY_FIELDS

    must_be_per_company = ("uid_number", "vat_number", "legal_form", "currency", "country")
    missing = [f for f in must_be_per_company if f not in ENTITY_FIELDS]
    assert not missing, f"Diese Entitäts-Felder fehlen im per-Gesellschaft-Feldsatz: {missing}"

    # Die IBAN ist Entität, läuft aber über die verschlüsselte Spalte (Sonderzweig in
    # ``_apply_entity_fields``) – sie steht deshalb bewusst NICHT in ENTITY_FIELDS.
    from app.services import sites
    assert "'iban'" in _code(sites._apply_entity_fields)

    dropped = (
        "trade_register_nr", "trade_register_canton", "share_capital",   # sagt die UID
        "qr_iban", "bank", "bic_swift",                                  # sagt die IBAN
        "vat_method", "vat_period",                                      # Buchhaltung (Phase 3)
        "default_payment_days", "default_skonto_pct", "default_skonto_days",  # Offerte
        "oss_active", "oss_reg_number", "vies_active",                   # nie ausgewertet
        "website",                                                       # abgeleitet (#309)
    )
    back = [f for f in dropped if f in ENTITY_FIELDS]
    assert not back, f"Gestrichene Felder sind zurück im Feldsatz: {back}"


def test_the_website_address_is_derived_not_typed():
    """Testnotiz #309: unter welcher Adresse die Website läuft, weiss das **Deployment** –
    kein Eingabefeld daneben, das beim ersten Domain-Wechsel still falsch wird.

    EINE Quelle (``sites.website_url`` ← ``FRONTEND_BASE_URL``); Impressum, Beleg-Briefkopf
    und die read-only Anzeige am Datensatz lesen alle sie."""
    from app.schemas.admin import CompanySettingsUpdate
    from app.services.sites import ENTITY_FIELDS, website_url

    assert "website" not in ENTITY_FIELDS
    assert "website" not in CompanySettingsUpdate.model_fields, \
        "Die Website-Adresse darf nicht wieder einsendbar werden"
    assert website_url() and not website_url().endswith("/")
    # Der zweite Leser (Beleg-Briefkopf) ist mit dem Dokumentmodul entfallen; die Regel
    # gilt unverändert für den, der geblieben ist.
    assert "website_url" in _source("routers/admin.py"), \
        "routers/admin.py muss die eine Ableitung lesen"


def test_a_company_never_loses_its_name():
    """Testnotiz #301: der Name ist Pflicht – und zwar hart, nicht als Formular-Kosmetik.

    Er ist zugleich das **Halter-Label** (``locations.location_label`` gibt für einen
    ``company``-Halter genau dieses Feld zurück): eine namenlose Gesellschaft liesse jede
    Standort-Anzeige leer, die auf sie zeigt. Anlegen prüfte das schon immer; Ändern nicht."""
    from app.services import sites

    # Anlegen (alles) und Ändern (nur, was kommt) fragen dieselbe Regel (``assert_identity``).
    assert sites.identity_problem({"legal_form": "AG"}, own=True) == "Name des Unternehmens fehlt"
    assert sites.identity_problem({"company_name": " "}, own=True, partial=True) == \
        "Name des Unternehmens fehlt"


def test_platform_config_is_never_editable_per_company():
    """Die Plattform-Konfiguration (Stripe, Shop, Rechtstexte) gilt der EINEN Website, nicht
    je Gesellschaft. Sie darf über den per-Gesellschaft-Pfad NICHT setzbar sein – sonst
    trüge jede Aussenstelle einen eigenen Stripe-Key (dieselbe Angabe an n Stellen).

    ``apply_update`` schreibt nur ``ENTITY_FIELDS`` (+ Bank-Chiffren); Plattform-Felder
    werden ignoriert."""
    from app.services.sites import ENTITY_FIELDS
    from app.services import sites

    assert "google_maps_api_key" not in ENTITY_FIELDS, "der Maps-Schlüssel kommt aus dem Deploy"

    # apply_update wählt strikt über ENTITY_FIELDS (+ iban) – kein setattr über
    # beliebige Keys, das Plattform-Felder durchliesse.
    apply_code = _code(sites._apply_entity_fields)
    assert "ENTITY_FIELDS" in apply_code
    assert "stripe" not in apply_code and "legal_documents" not in apply_code


def test_creating_a_company_is_full_and_equal():
    """Anlegen setzt keinen Rang (kein ``is_primary=...``) und trägt volle Entitäts-Felder."""
    from app.services import sites

    create_code = _code(sites._new)
    assert "is_primary" not in create_code, "Anlegen darf keine Rang-Markierung setzen"
    assert "_apply_entity_fields" in create_code, "Anlegen trägt den vollen Entitäts-Feldsatz"


def test_response_exposes_derived_role_not_a_stored_flag():
    """Die Antwort trägt ``is_operator`` (abgeleitet) + ``has_address`` – aber kein
    gespeichertes Rang-Flag."""
    from app.schemas.admin import CompanySettingsResponse

    fields = CompanySettingsResponse.model_fields
    assert "is_operator" in fields and "has_address" in fields
    assert "is_primary" not in fields, "kein gespeichertes Rang-Flag in der Antwort"


def test_our_own_bank_account_is_not_masked():
    """►►► **Die eigene IBAN steht ausgeschrieben da** (Testnotiz #870). ◄◄◄

    *«Dieser Wert war nicht ausgefüllt, und trotzdem hatte das ERP eine Bankverbindung
    anzugeben. Das System darf nicht auf einmal aus dem Nichts Bankverbindungen
    zaubern.»* – Es zauberte nichts: die IBAN war gespeichert, sie kam nur **maskiert**
    zurück («CH12 **** **** **** 8901») und stand im Browser als **Platzhalter**, also
    genau dort, wo eine Oberfläche sagt «hier ist nichts». Ein Unternehmen mit
    Bankverbindung sah damit aus wie eines ohne – und der QR-Einzahlungsschein daneben
    wie erfunden.

    **Sie ist kein Geheimnis**: sie steht auf jeder Rechnung, die wir stellen, und im
    QR-Code, den wir dem Zahlenden hinlegen – gegenüber denselben Leuten, die sie hier
    sehen. Maskiert wird, was der Empfänger nicht sehen *soll*; hier war es das, was er
    sehen *muss*, um zu prüfen, ob es stimmt.

    Bug-Formen: (a) das maskierte Feld ist zurück; (b) irgendwo wird wieder maskiert;
    (c) der Wert erreicht die Antwort gar nicht (dann bleibt das Feld leer wie zuvor).
    """
    from app.schemas.admin import CompanySettingsResponse
    from app.routers import admin

    fields = CompanySettingsResponse.model_fields
    assert "iban_masked" not in fields, (
        "Die maskierte IBAN ist zurück (a) – dann sieht ein Unternehmen mit "
        "Bankverbindung wieder aus wie eines ohne."
    )
    assert "iban" in fields, "Die Antwort nennt die Bankverbindung gar nicht mehr."
    # **Gelesen wird der CODE, nicht die Prosa**: die Begründung nennt die maskierte
    # Nummer, um zu sagen, warum es sie nicht mehr gibt – ein Wächter, der den Fliesstext
    # mitliest, schlägt an, weil jemand den Fehler *beschreibt*.
    body = _code(admin._company_response)
    assert not hasattr(admin, "_mask_iban") and "****" not in body, (
        "Es wird wieder maskiert (b)."
    )
    # (c) – das Attribut heisst wie das Feld der Antwort (B-47), also trägt sie es von
    # selbst; die Spalte heisst ebenso (Migration 176).
    from app.models import CompanySettings
    assert CompanySettings.iban.property.columns[0].name == "iban"
    company = CompanySettings(company_name="X", legal_form="AG", email="", is_own=True,
                              is_operator=False, is_active=True, country="CH",
                              currency="CHF", iban="CH9300762011623852957")
    company.id = 1
    assert CompanySettingsResponse.model_validate(company).iban == (
        "CH9300762011623852957"), (
        "Die IBAN erreicht die Antwort nicht (c) – ohne sie bleibt das Feld leer und "
        "sieht wieder aus wie ein nie ausgefülltes."
    )


# ─── Der Kern: das Ziel einer Bewegung ist SEIN Standort ─────────────────────────


def test_the_public_settings_name_only_the_maps_key_and_invent_nothing():
    """►►► **Ohne Anmeldung gibt es den Maps-Schlüssel – sonst nichts** (Cleanup Paket 4).

    Der Endpunkt lieferte Anschrift, UID und MWST, die niemand mehr las, und ohne Betreiber
    eine **erfundene** «Inexxio AG» mit info@inexxio.com. Plausible ist entfernt (E5) – sein
    Feld hatte die Antwort ohnehin nie erreicht, das Skript lud darum nie.

    Bug-Formen: (a) ein erfundener Firmenname ist zurück; (b) die Plausible-Domain ist zurück;
    (c) die Antwort trägt wieder Angaben ohne Leser; (d) der Schlüssel kommt wieder aus der
    Datenbank statt aus der Deploy-Konfiguration (ein Neuaufbau löschte ihn)."""
    from app.routers import admin
    code = _code(admin.get_public_settings)
    assert "Inexxio" not in code and "info@" not in code
    assert "plausible" not in code
    assert "google_maps_api_key" in code and "uid_number" not in code and "street" not in code
    assert "get_settings()" in code and "find_operator" not in code, "(d)"


def test_no_analytics_script_and_no_consent_layer():
    """Plausible war die **einzige** optionale Kategorie der Einwilligung – mit ihr gingen das
    Skript, der Cookie-Dialog und die Mess-Haken der Website (E5). Was ein Browser von hier
    laden oder wohin er senden darf, sagt die CSP der Hosting-Site (`firebase.json`): nur die
    Dienste, die das System braucht (Anmeldung, Karten, Zahlung, der eigene Dienst). Ein
    Mess-Dienst kommt nur über eine neue Adresse herein – und dann bricht dieser Test.

    Bug-Form: `https://plausible.io` (oder ein anderer Fremddienst) in `script-src`/`connect-src`."""
    import json
    hosting = json.loads((APP.parents[1] / "firebase.json").read_text(encoding="utf-8"))["hosting"]
    sites = hosting if isinstance(hosting, list) else [hosting]
    csp = [h["value"] for site in sites for block in site.get("headers", ())
           for h in block["headers"] if h["key"] == "Content-Security-Policy"]
    assert csp, "Keine CSP gefunden – der Wächter wäre blind."
    allowed = ("'self'", "'unsafe-inline'", "'unsafe-eval'", "https://*.firebaseapp.com",
               "https://maps.googleapis.com", "https://apis.google.com", "https://www.gstatic.com",
               "https://js.stripe.com", "https://*.js.stripe.com", "https://api.stripe.com",
               "https://checkout.stripe.com", "https://*.a.run.app",
               "https://identitytoolkit.googleapis.com", "https://securetoken.googleapis.com",
               "https://places.googleapis.com")
    for policy in csp:
        rules = dict((d.split()[0], d.split()[1:]) for d in policy.split(";") if d.strip())
        for directive in ("script-src", "connect-src"):
            foreign = [src for src in rules.get(directive, []) if src not in allowed]
            assert not foreign, f"{directive} erlaubt einen fremden Dienst: {foreign}"


def test_a_company_is_named_with_its_legal_form_everywhere(db, make_firm):
    """►►► **Unternehmensname · Abstand · Rechtsform – an EINER Stelle** (#910, #984). ◄◄◄

    Genannt wird dieselbe Gesellschaft in der Detailantwort (Feed und Kopfzeile lesen sie),
    auf der Gebietskarte und in der Referenzsuche – überall ``sites.legal_name``, mit seiner
    Ausnahme («Muster AG» + «AG» bleibt «Muster AG»). Die Oberfläche liest ihn
    (``organizationName``) und baut ihn nie selbst (``frontend/scripts/house.test.mjs``).

    Bug-Formen: (a) eine Antwort trägt den blossen Spaltenwert; (b) «AG AG»."""
    from app.routers.admin import _company_responses, _territory_map_response
    from app.services import record_labels
    from app.services.sites import legal_name

    tag = uuid.uuid4().hex[:6]
    firm = make_firm(f"Werk{tag}", "AG", own=True)
    twice = make_firm(f"Muster{tag} AG", "AG")
    assert legal_name(twice) == f"Muster{tag} AG", "(b)"
    want = f"Werk{tag} AG"
    assert _company_responses(db, [firm])[0].legal_name == want, "(a) Detail"
    names = {c.object_id: c.name for c in _territory_map_response(db).companies}
    assert names.get(firm.object_id) == want, "(a) Gebietskarte"
    found = {r.object_id: r.name for r in record_labels.search(db, f"Werk{tag}")}
    assert found.get(firm.object_id) == want, "(a) Referenzsuche"


def test_every_reader_of_the_territories_asks_the_one_rule(db, make_firm):
    """**Land ≻ Region ≻ Betreiber** steht einmal (``sites.owners``) – Rechnungssteller, Karte
    der Regionen, Karte der Länder und die Aufräum-Regel antworten gleich. Bug-Form: eine der
    drei früheren Abschriften antwortet anders (etwa die Karte ohne die Land-Ausnahme)."""
    from app.models import CompanyTerritory
    from app.services import geography, sites

    op = sites.operator(db)
    eu, li = make_firm(own=True), make_firm(own=True)
    region = geography.region_of_country("LI")
    sites.set_territory(db, region, eu.object_id)
    sites.set_territory(db, "LI", li.object_id)
    assert sites.company_for_country(db, "LI").id == li.id
    assert sites.company_for_country(db, "Liechtenstein").id == li.id
    neighbour = next(c for c, r in geography.COUNTRY_REGION.items() if r == region and c != "LI")
    assert sites.company_for_country(db, neighbour).id == eu.id
    assert sites.company_for_country(db, "").id == op.id
    assert sites.territory_map(db)[region] == eu.object_id
    countries = sites.country_map(db)
    assert countries["LI"] == li.object_id and countries[neighbour] == eu.object_id
    # Zurück an den Besitzer der Region: die Zeile geht, statt eine wirkungslose zu bleiben.
    sites.set_territory(db, "LI", eu.object_id)
    assert db.query(CompanyTerritory).filter(CompanyTerritory.region == "LI").first() is None
    assert sites.company_for_country(db, "LI").id == eu.id


def test_the_identity_of_a_company_is_one_rule_in_two_forms():
    """**Name, Rechtsform, UID, fremd nur Identität** – ``identity_problem`` ↔ ``assert_identity``
    (Anlegen, Ändern, Nennen fragen dieselbe Regel). Bug-Form: eine der Stellen prüfte eine Regel
    nicht mit (etwa das Ändern die Anschrift einer fremden Firma)."""
    import pytest

    from app.domain.errors import Rejected
    from app.services import sites

    cases = [
        ({"legal_form": "AG"}, False, False, "Name"),
        ({"company_name": "Muster"}, False, False, "Rechtsform"),
        ({"company_name": "Muster", "legal_form": "AG", "uid_number": "CHE-123"},
         False, False, "UID"),
        ({"company_name": "Muster", "legal_form": "AG", "iban": "CH93"}, False, False, "Bank"),
        ({"city": "Bern"}, False, True, "fremde Firma"),
        ({"legal_form": ""}, True, True, "Rechtsform"),
    ]
    for data, own, partial, word in cases:
        problem = sites.identity_problem(data, own=own, partial=partial, label="Muster AG")
        assert problem and word in problem, (data, problem)
        with pytest.raises(Rejected) as e:
            sites.assert_identity(data, own=own, partial=partial, label="Muster AG")
        assert e.value.detail == problem
    assert sites.identity_problem({"company_name": "Muster", "legal_form": "AG",
                                   "iban": "CH93"}, own=True) is None
    assert sites.identity_problem({"city": "Bern"}, own=True, partial=True) is None
