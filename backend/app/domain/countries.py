"""**Die Länder** – welche es zur Wahl gibt, wie sie heissen, welche Währung und welche
steuerlichen Kennungen sie haben. EINE Quelle für Dienst und Oberfläche
(``scripts/dump_vocab`` → ``frontend/src/lib/vocab.ts``); vorher hielt das Frontend drei Listen
von Hand, eine davon ausdrücklich als «Spiegel von services/sites».

Gespeichert wird das Land einer **Person** (Adressbuch) als ISO-2, das einer **Firma** als
Klarname («Schweiz») – beides liest ``services/address.iso2`` über ``ALIASES``. Diese Datei
ändert keine Speicherform.
"""

from dataclasses import dataclass

#: ►►► **Ländername (klein) → ISO-2** – was ``services/address.iso2`` kennt; alles andere mit zwei
#: Buchstaben gilt als ISO-2, sonst die Schweiz (Sitz des Unternehmens).
ALIASES: dict[str, str] = {
    "schweiz": "CH", "switzerland": "CH", "suisse": "CH", "svizzera": "CH", "ch": "CH",
    "deutschland": "DE", "germany": "DE", "de": "DE",
    "österreich": "AT", "oesterreich": "AT", "austria": "AT", "at": "AT",
    "frankreich": "FR", "france": "FR", "fr": "FR",
    "italien": "IT", "italy": "IT", "it": "IT",
    "liechtenstein": "LI", "li": "LI",
    "usa": "US", "vereinigte staaten": "US", "united states": "US", "us": "US",
    "grossbritannien": "GB", "united kingdom": "GB", "uk": "GB", "gb": "GB",
    "niederlande": "NL", "netherlands": "NL", "nl": "NL",
    "belgien": "BE", "belgium": "BE", "be": "BE",
    "spanien": "ES", "spain": "ES", "es": "ES",
}

#: ►►► **ISO-2 → Funktionswährung** (Vorbelegung einer Gesellschaft, editierbar); sonst CHF
#: (``services/sites.currency_for_country``). Die Oberfläche schlägt dieselbe vor.
CURRENCY: dict[str, str] = {
    "CH": "CHF", "LI": "CHF",
    "US": "USD",
    "GB": "GBP",
    "DE": "EUR", "AT": "EUR", "FR": "EUR", "IT": "EUR", "ES": "EUR", "NL": "EUR",
    "BE": "EUR", "IE": "EUR", "PT": "EUR", "FI": "EUR", "LU": "EUR",
}


@dataclass(frozen=True)
class Country:
    """Ein Land zur Wahl – ``name`` ist der Klarname, so speichert eine Firma ihr Land."""

    iso2: str
    name: str


#: ►►► **Das Land einer Firma** – die Wahl im Datensatz (Klarname, in dieser Reihenfolge).
COMPANY_COUNTRIES: tuple[Country, ...] = (
    Country("CH", "Schweiz"), Country("DE", "Deutschland"), Country("AT", "Österreich"),
    Country("FR", "Frankreich"), Country("IT", "Italien"), Country("LI", "Liechtenstein"),
    Country("US", "USA"), Country("GB", "Grossbritannien"), Country("ES", "Spanien"),
    Country("NL", "Niederlande"), Country("BE", "Belgien"), Country("LU", "Luxemburg"),
    Country("PT", "Portugal"), Country("IE", "Irland"),
)

#: ►►► **Das Land einer Anschrift im Adressbuch** (ISO-2; die Oberfläche übersetzt den Namen).
ADDRESS_COUNTRIES: tuple[str, ...] = ("CH", "DE", "AT", "FR", "IT", "LI")


@dataclass(frozen=True)
class TaxId:
    """Eine steuerliche Kennung: wie sie dort heisst, und ein Beispiel (Platzhalter)."""

    label: str
    example: str


@dataclass(frozen=True)
class TaxIds:
    """Was eine Firma in diesem Land führt – ``vat = None``: keine MWST, das Feld entfällt."""

    uid: TaxId
    vat: TaxId | None


#: ►►► **Steuerliche Kennungen je Land** – gefragt wird nur, was es dort gibt.
TAX_IDS: dict[str, TaxIds] = {
    "CH": TaxIds(TaxId("UID", "CHE-123.456.789"), TaxId("MWST-Nummer", "CHE-123.456.789 MWST")),
    "LI": TaxIds(TaxId("UID", "FL-0002.123.456-7"), TaxId("MWST-Nummer", "12345")),
    "DE": TaxIds(TaxId("Steuernummer", "12/345/67890"), TaxId("USt-IdNr.", "DE123456789")),
    "AT": TaxIds(TaxId("Firmenbuchnummer", "FN 123456a"), TaxId("UID-Nummer", "ATU12345678")),
    # Keine bundesweite Mehrwertsteuer – das Feld entfällt.
    "US": TaxIds(TaxId("EIN", "12-3456789"), None),
    "GB": TaxIds(TaxId("Company number", "12345678"), TaxId("VAT number", "GB123456789")),
    "FR": TaxIds(TaxId("SIREN", "123456789"), TaxId("Numéro de TVA", "FR12345678901")),
    "IT": TaxIds(TaxId("Codice fiscale", "12345678901"), TaxId("Partita IVA", "IT12345678901")),
    "ES": TaxIds(TaxId("NIF", "B12345678"), TaxId("NIF-IVA", "ESB12345678")),
    "NL": TaxIds(TaxId("KvK-nummer", "12345678"), TaxId("Btw-nummer", "NL123456789B01")),
}

#: Kein Eintrag → Steuernummer, USt-Nummer freiwillig.
TAX_IDS_DEFAULT = TaxIds(TaxId("Steuernummer", ""), TaxId("USt-Nummer (optional)", ""))

# Jedes Land, das eine Firma wählen kann, kennt auch ``iso2`` – sonst würde «Luxemburg» still zur
# Schweiz (Steuersatz, Währung, Gebiet). Die Wahl IST die Quelle, nie eine zweite Liste.
ALIASES.update({c.name.lower(): c.iso2 for c in COMPANY_COUNTRIES})
ALIASES.update({c.iso2.lower(): c.iso2 for c in COMPANY_COUNTRIES})
#: Der Klarname je Code – so steht das Land auf Papier und in der Mail («Deutschland», nie «DE»).
NAMES: dict[str, str] = {c.iso2: c.name for c in COMPANY_COUNTRIES}


#: ►► **Die Länder (ISO-2) je Region** – umfassend über die realistisch relevanten Länder; die
#:    Weltkarte (``services/geography``) und die Personalangaben lesen hier. ◄◄
BY_REGION: dict[str, tuple[str, ...]] = {
    "NAM": ("US", "CA"),
    "LATAM": (
        "MX", "GT", "BZ", "SV", "HN", "NI", "CR", "PA", "CO", "VE", "EC", "PE", "BO", "CL",
        "AR", "UY", "PY", "BR", "GY", "SR", "GF", "CU", "DO", "HT", "JM", "TT", "BS", "BB",
        "PR", "AG", "DM", "GD", "KN", "LC", "VC", "AI", "AW", "KY", "BM", "CW", "SX", "TC",
        "VG", "VI", "GP", "MQ", "BQ",
    ),
    "EUR": (
        "AL", "AD", "AT", "BA", "BE", "BG", "BY", "CH", "CY", "CZ", "DE", "DK", "EE", "ES",
        "FI", "FO", "FR", "GB", "GI", "GR", "HR", "HU", "IE", "IS", "IT", "LI", "LT", "LU",
        "LV", "MC", "MD", "ME", "MK", "MT", "NL", "NO", "PL", "PT", "RO", "RS", "RU", "SE",
        "SI", "SK", "SM", "UA", "VA", "XK", "GG", "JE", "IM", "AX",
    ),
    "MEA": ("AE", "BH", "IQ", "IR", "IL", "JO", "KW", "LB", "OM", "PS", "QA", "SA", "SY",
            "TR", "YE", "AM", "AZ", "GE"),
    "AFR": (
        "DZ", "AO", "BJ", "BW", "BF", "BI", "CM", "CV", "CF", "TD", "KM", "CG", "CD", "CI",
        "DJ", "EG", "GQ", "ER", "SZ", "ET", "GA", "GM", "GH", "GN", "GW", "KE", "LS", "LR",
        "LY", "MG", "MW", "ML", "MR", "MU", "MA", "MZ", "NA", "NE", "NG", "RW", "ST", "SN",
        "SC", "SL", "SO", "ZA", "SS", "SD", "TZ", "TG", "TN", "UG", "ZM", "ZW",
    ),
    "ASIA": (
        "AF", "BD", "BT", "BN", "KH", "CN", "HK", "IN", "ID", "JP", "KZ", "KG", "LA", "MO",
        "MY", "MV", "MN", "MM", "NP", "KP", "KR", "PK", "PH", "SG", "LK", "TW", "TJ", "TH",
        "TM", "UZ", "VN",
    ),
    "OCE": ("AU", "NZ", "FJ", "PG", "SB", "VU", "WS", "TO", "KI", "FM", "MH", "NR", "PW",
            "TV", "NC", "PF", "GU", "AS", "CK", "NU", "TK"),
}

#: Jedes Land, das das ERP kennt.
ISO2: frozenset[str] = frozenset(cc for ccs in BY_REGION.values() for cc in ccs)
