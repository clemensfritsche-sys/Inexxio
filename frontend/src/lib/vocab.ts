// ⚠ GENERIERT aus backend/app/domain/… – NICHT EDITIEREN.
//   Neu erzeugen: cd backend && python -m scripts.dump_vocab
//
// **Das Vokabular ist eine Quelle, kein Spiegel.** Ein neuer Schlüssel wird ausschliesslich
// im Backend ergänzt. Was die Oberfläche selbst hält (Symbol, Farbwert, Hover-Satz), tippt
// sie gegen die Typen hier (`Record<ModuleKey, …>`) – fehlt ein Eintrag, baut sie nicht.

/** Instanz-Arten (`models/instance.KINDS`). */
export const INSTANCE_KINDS = ["einzeln", "batch"] as const;
export type InstanceKind = (typeof INSTANCE_KINDS)[number];

/** Die Prozessschrittmodule (`domain/modules.KEYS`). */
export const MODULE_KEYS = ["datenerfassung", "aussondern", "bewegen", "beleg", "verbrauch"] as const;
export type ModuleKey = (typeof MODULE_KEYS)[number];

/** Die Farbfamilie je Modul (`Module.tone`). */
export const MODULE_TONES = {
  "datenerfassung": "slate",
  "aussondern": "clay",
  "bewegen": "moss",
  "beleg": "plum",
  "verbrauch": "sand",
} as const;

export type ModuleTone = (typeof MODULE_TONES)[ModuleKey];

/** Die Kompetenzen – eine Liste (`domain/competences`). */
export const COMPETENCES = ["Kommunizieren", "Verrechnen", "Bewegen", "Bauen", "Prüfen", "Schweissen", "Elektrik", "Kranprüfung"] as const;
export type Competence = (typeof COMPETENCES)[number];

/** Die Vorgabe je Modul (`Module.competence`), am Schritt tauschbar, wo `MODULE_COMPETENCE_CHOOSABLE` es sagt. */
export const MODULE_COMPETENCES = {
  "datenerfassung": "Prüfen",
  "aussondern": "Bewegen",
  "bewegen": "Bewegen",
  "beleg": "Verrechnen",
  "verbrauch": "Bauen",
} as const;

/** Module, an deren Schritt die Kompetenz wählbar ist (`Module.choosable`); sonst steht sie fest. */
export const MODULE_COMPETENCE_CHOOSABLE = ["datenerfassung", "verbrauch"] as const;
export type ChoosableModule = (typeof MODULE_COMPETENCE_CHOOSABLE)[number];

/** Module mit Anleitung am Schritt (`Module.guides`). */
export const MODULE_GUIDES = ["verbrauch"] as const;
export type GuidedModule = (typeof MODULE_GUIDES)[number];

/** Module mit Unterlagen und Hilfsmitteln am Schritt (`Module.equips`). */
export const MODULE_EQUIPS = ["datenerfassung", "verbrauch"] as const;
export type EquippedModule = (typeof MODULE_EQUIPS)[number];

/** Grenzen der Anleitung und der Listen am Schritt (`domain/modules`). */
export const STEP_LIMITS = { guide: 20, point: 120, refs: 10 } as const;

/** Allgemeintoleranz ISO 2768-m: [bis mm, ± mm] (`domain/step.ISO_2768_M`). */
export const ISO_2768_M: readonly (readonly [number, number])[] = [[6, 0.1], [30, 0.2], [120, 0.3], [400, 0.5], [1000, 0.8], [2000, 1.2], [4000, 2.0]] as const;

/** Erfassungspunkt-Typen (`domain/capture_types.KEYS`). */
export const CAPTURE_KEYS = ["text", "bool", "photo", "signature", "measure"] as const;
export type CaptureKey = (typeof CAPTURE_KEYS)[number];

/** Aussondern: Ausprägung → Verb (`Aussondern.ACTIONS`). */
export const DISPOSAL_ACTIONS = {
  "scrap": "Verschrotten",
  "block": "Sperren",
} as const;
export type DisposalMode = keyof typeof DISPOSAL_ACTIONS;

/** Die Richtungen eines Geldvorgangs (`voucher.DIRECTIONS`) – `weQuote`: wir nennen den Preis (`quoted_by`). */
export const VOUCHER_DIRECTIONS = {
  "in": {"label": "Einnahme", "hint": "Einnahme – wir stellen Rechnung, Geld kommt herein.", "partyRef": false, "weQuote": true},
  "out": {"label": "Ausgabe", "hint": "Ausgabe – wir bekommen Rechnung, Geld geht hinaus.", "partyRef": true, "weQuote": false},
} as const;
export type VoucherDirectionKey = keyof typeof VOUCHER_DIRECTIONS;

/** Die Gegenpartei – in beiden Richtungen gleich (`voucher.PARTY`). */
export const VOUCHER_PARTY = "Partner";

/** Wie eine Menge mit Inhalt gezeigt wird (`content.SHOWN`): Einheit → [grössere Einheit, Faktor] – 23'000 mm → 23 m. */
export const CONTENT_SHOWN = {
  "mm": ["m", 1000],
} as const;

/** So fein darf eine Menge sein (`content.DECIMALS`). */
export const CONTENT_DECIMALS = 3;

/** Das eine Wort für die Leistung – am Modul und am Beleg (`voucher.TASK`). */
export const VOUCHER_TASK = "Leistungsbeschreibung";

/** «Dieser Artikel» als vorgegebener Preis in der Vorlage (`Beleg.THIS`). */
export const PRICE_THIS_ARTICLE = "self";

/** Stufen und Ausgänge eines Geldvorgangs (`voucher.STAGES`, `DONE`, `CANCELLED`) – Schlüssel, keine Wörter. */
export const VOUCHER_STAGE = {
  "offer": "offer",
  "agreed": "agreed",
  "billed": "billed",
  "done": "done",
  "cancelled": "cancelled",
} as const;
export type VoucherStageKey = keyof typeof VOUCHER_STAGE;

/** Der Stand eines Belegs – Karte und Zahlungsliste (`voucher.STATES`): Schlüssel → Wort. */
export const VOUCHER_STATES = {
  "open": "Offen",
  "partial": "Teilweise bezahlt",
  "overdue": "Überfällig",
  "overpaid": "Überzahlt",
  "settled": "Beglichen",
  "void": "Storniert",
} as const;
export type VoucherStateKey = keyof typeof VOUCHER_STATES;

/** Zustände einer Angebotszeile (`voucher.ASKED` …). */
export const QUOTE_STATE = {
  "asked": "angefragt",
  "quoted": "offeriert",
  "declined": "abgelehnt",
  "chosen": "gewaehlt",
} as const;

/** Was das Modul dem Beleg vorgeben darf (`Beleg.PRESETS` / `PRESET_LABELS`), in dieser Reihenfolge. */
export const VOUCHER_PRESET_LABELS = {
  "payment_days": "Zahlungsfrist",
  "lead_days": "Lieferfrist",
  "valid_days": "Gültig",
  "incoterm": "Lieferbedingung",
  "ownership": "Eigentum",
} as const;
export type VoucherPresetKey = keyof typeof VOUCHER_PRESET_LABELS;

/** Wem die Stücke danach gehören (`voucher.OWNERSHIP`). */
export const VOUCHER_OWNERSHIP = [{"value": "party", "label": "geht an die Partei"}, {"value": "us", "label": "geht an uns"}] as const;
export type VoucherOwnership = (typeof VOUCHER_OWNERSHIP)[number];

/** Die Klauseln der Incoterms 2020 (`incoterms.INCOTERMS`). */
export const INCOTERMS = [{"key": "EXW", "label": "Ab Werk"}, {"key": "FCA", "label": "Frei Frachtführer"}, {"key": "CPT", "label": "Frachtfrei"}, {"key": "CIP", "label": "Frachtfrei versichert"}, {"key": "DAP", "label": "Geliefert benannter Ort"}, {"key": "DPU", "label": "Geliefert entladen"}, {"key": "DDP", "label": "Geliefert verzollt"}, {"key": "FAS", "label": "Frei Längsseite Schiff"}, {"key": "FOB", "label": "Frei an Bord"}, {"key": "CFR", "label": "Kosten und Fracht"}, {"key": "CIF", "label": "Kosten, Versicherung, Fracht"}] as const;
export type Incoterm = (typeof INCOTERMS)[number];

/** Versandarten einer E-Mail (`communication.DELIVERIES`). */
export const DELIVERY_LABELS = {
  "mail": "Mail",
  "circular": "Rundschreiben",
  "newsletter": "Newsletter",
} as const;
export type DeliveryKey = keyof typeof DELIVERY_LABELS;

/** Das Wort der Anrede einer Mail (`communication.GREETING`). */
export const GREETING = "Guten Tag";

/** «Re:», «AW:», «Fwd:» … vor einem Betreff – ein Muster, gelesen mit `i` (`communication.REPLY_PREFIX`). */
export const REPLY_PREFIX = "^\\s*((re|aw|antw|fw|fwd|wg|sv|vs|tr)\\s*(\\[\\d+\\])?\\s*:\\s*)+";

/** Arten eines Kanals (`communication.CHANNELS` + Postfach). */
export const CHANNEL_KINDS = ["phone", "internal", "note", "email"] as const;
export type ChannelKind = (typeof CHANNEL_KINDS)[number];

/** Lucide-Namen der Zeiterfassung (`timekeeping.ARTS`, `HINTS`). */
export const TIME_ICON_NAMES = ["sun", "thermometer", "activity", "shield", "baby", "calendar-check", "calendar-x", "alert-triangle", "octagon-alert", "file-warning"] as const;
export type TimeIconName = (typeof TIME_ICON_NAMES)[number];

/** Takte der Wiederholung (`loop.EVERY`). */
export const LOOP_EVERY = {
  "week": "wöchentlich",
  "month": "monatlich",
  "quarter": "vierteljährlich",
  "half": "halbjährlich",
  "year": "jährlich",
} as const;
export type LoopEvery = keyof typeof LOOP_EVERY;

/** Was eine Wiederholung je Zeile nimmt (`loop.TAKES`). */
export const LOOP_TAKES = {
  "same": "gleiche Einzelinstanzen",
  "fifo": "FIFO",
  "new": "neu erzeugt",
} as const;
export type LoopTake = keyof typeof LOOP_TAKES;

/** Das eine Datum am Auftrag (`order_date.KINDS`): Wort im Prozessbild. */
export const ORDER_DATE_KINDS = {
  "until": "bis",
  "from": "ab",
} as const;
export type OrderDateKind = keyof typeof ORDER_DATE_KINDS;

/** Das Land einer Firma – die Wahl, gespeichert als Klarname (`countries.COMPANY_COUNTRIES`). */
export const COMPANY_COUNTRIES = [{"iso2": "CH", "name": "Schweiz"}, {"iso2": "DE", "name": "Deutschland"}, {"iso2": "AT", "name": "Österreich"}, {"iso2": "FR", "name": "Frankreich"}, {"iso2": "IT", "name": "Italien"}, {"iso2": "LI", "name": "Liechtenstein"}, {"iso2": "US", "name": "USA"}, {"iso2": "GB", "name": "Grossbritannien"}, {"iso2": "ES", "name": "Spanien"}, {"iso2": "NL", "name": "Niederlande"}, {"iso2": "BE", "name": "Belgien"}, {"iso2": "LU", "name": "Luxemburg"}, {"iso2": "PT", "name": "Portugal"}, {"iso2": "IE", "name": "Irland"}] as const;
export type CompanyCountry = (typeof COMPANY_COUNTRIES)[number];

/** Das Land einer Anschrift im Adressbuch, als ISO-2 (`countries.ADDRESS_COUNTRIES`). */
export const ADDRESS_COUNTRIES = ["CH", "DE", "AT", "FR", "IT", "LI"] as const;
export type AddressCountry = (typeof ADDRESS_COUNTRIES)[number];

/** Ländername (klein) → ISO-2 – was der Dienst kennt (`countries.ALIASES`, `services/address.iso2`). */
export const COUNTRY_ALIASES = {
  "schweiz": "CH",
  "switzerland": "CH",
  "suisse": "CH",
  "svizzera": "CH",
  "ch": "CH",
  "deutschland": "DE",
  "germany": "DE",
  "de": "DE",
  "österreich": "AT",
  "oesterreich": "AT",
  "austria": "AT",
  "at": "AT",
  "frankreich": "FR",
  "france": "FR",
  "fr": "FR",
  "italien": "IT",
  "italy": "IT",
  "it": "IT",
  "liechtenstein": "LI",
  "li": "LI",
  "usa": "US",
  "vereinigte staaten": "US",
  "united states": "US",
  "us": "US",
  "grossbritannien": "GB",
  "united kingdom": "GB",
  "uk": "GB",
  "gb": "GB",
  "niederlande": "NL",
  "netherlands": "NL",
  "nl": "NL",
  "belgien": "BE",
  "belgium": "BE",
  "be": "BE",
  "spanien": "ES",
  "spain": "ES",
  "es": "ES",
  "luxemburg": "LU",
  "portugal": "PT",
  "irland": "IE",
  "lu": "LU",
  "pt": "PT",
  "ie": "IE",
} as const;

/** ISO-2 → Funktionswährung, der Vorschlag beim Land (`countries.CURRENCY`, `sites.currency_for_country`). */
export const COUNTRY_CURRENCY = {
  "CH": "CHF",
  "LI": "CHF",
  "US": "USD",
  "GB": "GBP",
  "DE": "EUR",
  "AT": "EUR",
  "FR": "EUR",
  "IT": "EUR",
  "ES": "EUR",
  "NL": "EUR",
  "BE": "EUR",
  "IE": "EUR",
  "PT": "EUR",
  "FI": "EUR",
  "LU": "EUR",
} as const;

/** Steuerliche Kennungen je Land – `vat: null`: keine MWST (`countries.TAX_IDS`). */
export const TAX_IDS = {
  "CH": {"uid": {"label": "UID", "example": "CHE-123.456.789"}, "vat": {"label": "MWST-Nummer", "example": "CHE-123.456.789 MWST"}},
  "LI": {"uid": {"label": "UID", "example": "FL-0002.123.456-7"}, "vat": {"label": "MWST-Nummer", "example": "12345"}},
  "DE": {"uid": {"label": "Steuernummer", "example": "12/345/67890"}, "vat": {"label": "USt-IdNr.", "example": "DE123456789"}},
  "AT": {"uid": {"label": "Firmenbuchnummer", "example": "FN 123456a"}, "vat": {"label": "UID-Nummer", "example": "ATU12345678"}},
  "US": {"uid": {"label": "EIN", "example": "12-3456789"}, "vat": null},
  "GB": {"uid": {"label": "Company number", "example": "12345678"}, "vat": {"label": "VAT number", "example": "GB123456789"}},
  "FR": {"uid": {"label": "SIREN", "example": "123456789"}, "vat": {"label": "Numéro de TVA", "example": "FR12345678901"}},
  "IT": {"uid": {"label": "Codice fiscale", "example": "12345678901"}, "vat": {"label": "Partita IVA", "example": "IT12345678901"}},
  "ES": {"uid": {"label": "NIF", "example": "B12345678"}, "vat": {"label": "NIF-IVA", "example": "ESB12345678"}},
  "NL": {"uid": {"label": "KvK-nummer", "example": "12345678"}, "vat": {"label": "Btw-nummer", "example": "NL123456789B01"}},
} as const;

/** Ohne Eintrag in `TAX_IDS` (`countries.TAX_IDS_DEFAULT`). */
export const TAX_IDS_DEFAULT = {"uid": {"label": "Steuernummer", "example": ""}, "vat": {"label": "USt-Nummer (optional)", "example": ""}} as const;

/** Jedes Land, das das ERP kennt, als ISO-2 (`countries.ISO2`) – den Namen sagt der Browser (`Intl.DisplayNames`) in der Sprache der Seite. */
export const COUNTRIES = ["AD", "AE", "AF", "AG", "AI", "AL", "AM", "AO", "AR", "AS", "AT", "AU", "AW", "AX", "AZ", "BA", "BB", "BD", "BE", "BF", "BG", "BH", "BI", "BJ", "BM", "BN", "BO", "BQ", "BR", "BS", "BT", "BW", "BY", "BZ", "CA", "CD", "CF", "CG", "CH", "CI", "CK", "CL", "CM", "CN", "CO", "CR", "CU", "CV", "CW", "CY", "CZ", "DE", "DJ", "DK", "DM", "DO", "DZ", "EC", "EE", "EG", "ER", "ES", "ET", "FI", "FJ", "FM", "FO", "FR", "GA", "GB", "GD", "GE", "GF", "GG", "GH", "GI", "GM", "GN", "GP", "GQ", "GR", "GT", "GU", "GW", "GY", "HK", "HN", "HR", "HT", "HU", "ID", "IE", "IL", "IM", "IN", "IQ", "IR", "IS", "IT", "JE", "JM", "JO", "JP", "KE", "KG", "KH", "KI", "KM", "KN", "KP", "KR", "KW", "KY", "KZ", "LA", "LB", "LC", "LI", "LK", "LR", "LS", "LT", "LU", "LV", "LY", "MA", "MC", "MD", "ME", "MG", "MH", "MK", "ML", "MM", "MN", "MO", "MQ", "MR", "MT", "MU", "MV", "MW", "MX", "MY", "MZ", "NA", "NC", "NE", "NG", "NI", "NL", "NO", "NP", "NR", "NU", "NZ", "OM", "PA", "PE", "PF", "PG", "PH", "PK", "PL", "PR", "PS", "PT", "PW", "PY", "QA", "RO", "RS", "RU", "RW", "SA", "SB", "SC", "SD", "SE", "SG", "SI", "SK", "SL", "SM", "SN", "SO", "SR", "SS", "ST", "SV", "SX", "SY", "SZ", "TC", "TD", "TG", "TH", "TJ", "TK", "TM", "TN", "TO", "TR", "TT", "TV", "TW", "TZ", "UA", "UG", "US", "UY", "UZ", "VA", "VC", "VE", "VG", "VI", "VN", "VU", "WS", "XK", "YE", "ZA", "ZM", "ZW"] as const;
export type CountryCode = (typeof COUNTRIES)[number];

/** Die Kantone (`timekeeping.CANTONS`): Kürzel und Name. */
export const CANTONS = [{"code": "AG", "name": "Aargau"}, {"code": "AI", "name": "Appenzell Innerrhoden"}, {"code": "AR", "name": "Appenzell Ausserrhoden"}, {"code": "BE", "name": "Bern"}, {"code": "BL", "name": "Basel-Landschaft"}, {"code": "BS", "name": "Basel-Stadt"}, {"code": "FR", "name": "Freiburg"}, {"code": "GE", "name": "Genf"}, {"code": "GL", "name": "Glarus"}, {"code": "GR", "name": "Graubünden"}, {"code": "JU", "name": "Jura"}, {"code": "LU", "name": "Luzern"}, {"code": "NE", "name": "Neuenburg"}, {"code": "NW", "name": "Nidwalden"}, {"code": "OW", "name": "Obwalden"}, {"code": "SG", "name": "St. Gallen"}, {"code": "SH", "name": "Schaffhausen"}, {"code": "SO", "name": "Solothurn"}, {"code": "SZ", "name": "Schwyz"}, {"code": "TG", "name": "Thurgau"}, {"code": "TI", "name": "Tessin"}, {"code": "UR", "name": "Uri"}, {"code": "VD", "name": "Waadt"}, {"code": "VS", "name": "Wallis"}, {"code": "ZG", "name": "Zug"}, {"code": "ZH", "name": "Zürich"}] as const;
export type Canton = (typeof CANTONS)[number];

/** Die Arten der Personalangaben, in dieser Reihenfolge (`staff_facts.CATALOG`) – `by`: die Person meldet oder nur der Admin. */
export const STAFF_FACT_KINDS = {
  "ahv_nr": {"label": "AHV-Nummer", "by": "person", "keyed": false},
  "sex": {"label": "Geschlecht", "by": "person", "keyed": false},
  "civil_status": {"label": "Zivilstand", "by": "person", "keyed": false},
  "nationality": {"label": "Staatsangehörigkeit", "by": "person", "keyed": false},
  "permit": {"label": "Ausländerausweis", "by": "person", "keyed": false},
  "church": {"label": "Kirchensteuer", "by": "person", "keyed": false},
  "iban": {"label": "Lohnkonto", "by": "person", "keyed": false},
  "child": {"label": "Kind", "by": "person", "keyed": true},
  "spouse": {"label": "Ehegatte", "by": "person", "keyed": false},
  "other_employment": {"label": "Weitere Erwerbstätigkeit", "by": "person", "keyed": false},
  "allowance": {"label": "Familienzulage", "by": "admin", "keyed": true},
  "bvg": {"label": "Beitrag Pensionskasse", "by": "admin", "keyed": false},
  "qst_tariff": {"label": "Quellensteuer-Tarif", "by": "admin", "keyed": false},
  "sick_days_taken": {"label": "Krankheitstage bei Steiner", "by": "admin", "keyed": false},
  "notice": {"label": "Kündigung", "by": "admin", "keyed": false},
} as const;
export type StaffFactKind = keyof typeof STAFF_FACT_KINDS;

/** Je Art der Titel jedes Feldes (`Field(title=…)`). */
export const STAFF_FACT_TITLES = {
  "ahv_nr": {"number": "AHV-Nummer"},
  "sex": {"sex": "Geschlecht"},
  "civil_status": {"status": "Zivilstand"},
  "nationality": {"countries": "Staatsangehörigkeiten"},
  "permit": {"kind": "Art des Ausweises", "valid_until": "Gültig bis", "document_id": "Ausweis (Dokument)"},
  "church": {"member": "Mitglied einer Landeskirche"},
  "iban": {"iban": "IBAN", "holder": "Kontoinhaber (wenn nicht ich)"},
  "child": {"first_name": "Vorname", "last_name": "Name", "born": "Geburtsdatum", "country": "Wohnland", "ahv_nr": "AHV-Nummer des Kindes", "relation": "Beziehung"},
  "spouse": {"swiss_or_c": "Schweizer Pass oder Niederlassung C", "employed": "Erwerbstätig", "work_country": "Arbeitsland", "work_canton": "Arbeitskanton"},
  "other_employment": {"pensum": "Pensum anderswo (%)", "replacement_pensum": "Ersatzeinkommen (%)"},
  "allowance": {"kind": "Art", "amount": "Differenzbetrag je Monat", "until": "Bis", "disabled": "Erwerbsunfähig", "document_id": "Verfügung (Dokument)"},
  "bvg": {"employee": "Anteil Person je Monat", "employer": "Anteil Firma je Monat", "provisional": "Vorläufig"},
  "qst_tariff": {"code": "Tarifcode", "canton": "Kanton"},
  "sick_days_taken": {"days": "Tage"},
  "notice": {"by": "Wie es endet", "immediate": "Fristlos", "requested_exit": "Genannter Termin", "bans_checked": "Übrige Sperrgründe geprüft", "document_id": "Schreiben (Dokument)", "deduct_ok": "Abzug bestätigt"},
} as const;

/** Je Art die Wörter der Auswahlfelder: Feld → Wert → Wort (`Kind.words`). */
export const STAFF_FACT_CHOICES = {
  "sex": {"sex": {"female": "weiblich", "male": "männlich"}},
  "civil_status": {"status": {"single": "ledig", "married": "verheiratet", "registered": "eingetragene Partnerschaft", "separated": "getrennt", "divorced": "geschieden", "dissolved": "aufgelöste Partnerschaft", "widowed": "verwitwet"}},
  "permit": {"kind": {"B": "B – Aufenthalt", "C": "C – Niederlassung", "Ci": "Ci – Familie von Diplomaten", "L": "L – Kurzaufenthalt", "G": "G – Grenzgänger", "F": "F – vorläufig aufgenommen", "N": "N – Asylsuchende", "S": "S – Schutzstatus"}},
  "child": {"relation": {"own": "eigenes Kind", "step": "Stiefkind", "foster": "Pflegekind"}},
  "allowance": {"kind": {"child": "Kinderzulage", "education": "Ausbildungszulage", "difference": "Differenzzahlung"}},
  "notice": {"by": {"employee": "Kündigung durch die Person", "company": "Kündigung durch die Firma", "mutual": "Aufhebungsvertrag", "fixed_end": "Befristung endet", "death": "Tod"}},
} as const;

/** Was die Person davon im Konto liest – jedes Wort ist in jeder Sprache übersetzt (`src/i18n`, Wächter `scripts/i18n.test.mjs`). */
export const STAFF_FACT_WORDS = ["AHV-Nummer", "Geschlecht", "weiblich", "männlich", "Zivilstand", "ledig", "verheiratet", "eingetragene Partnerschaft", "getrennt", "geschieden", "aufgelöste Partnerschaft", "verwitwet", "Staatsangehörigkeit", "Staatsangehörigkeiten", "Ausländerausweis", "Art des Ausweises", "Gültig bis", "Ausweis (Dokument)", "B – Aufenthalt", "C – Niederlassung", "Ci – Familie von Diplomaten", "L – Kurzaufenthalt", "G – Grenzgänger", "F – vorläufig aufgenommen", "N – Asylsuchende", "S – Schutzstatus", "Kirchensteuer", "Mitglied einer Landeskirche", "Lohnkonto", "IBAN", "Kontoinhaber (wenn nicht ich)", "Kind", "Vorname", "Name", "Geburtsdatum", "Wohnland", "AHV-Nummer des Kindes", "Beziehung", "eigenes Kind", "Stiefkind", "Pflegekind", "Ehegatte", "Schweizer Pass oder Niederlassung C", "Erwerbstätig", "Arbeitsland", "Arbeitskanton", "Weitere Erwerbstätigkeit", "Pensum anderswo (%)", "Ersatzeinkommen (%)"] as const;
export type StaffFactWord = (typeof STAFF_FACT_WORDS)[number];

/** Pflicht für jede Anstellung mit Lohn (`staff_facts.REQUIRED`). */
export const STAFF_FACT_REQUIRED = ["ahv_nr", "sex", "civil_status", "nationality", "iban"] as const;
export type RequiredStaffFact = (typeof STAFF_FACT_REQUIRED)[number];

/** Die Lohnarten einer Zeile von Hand und ihr Wort (`payroll.BY_HAND` · `WAGE_KINDS`). */
export const PAY_LINE_ARTS = {
  "bonus": "Bonus / Gratifikation",
  "back_pay": "Nachzahlung laufendes Jahr",
  "back_pay_prior": "Nachzahlung Vorjahr",
  "correction": "Korrektur (Lohn)",
  "allowance_back_pay": "Nachzahlung Familienzulage",
  "accident_allowance": "Unfalltaggeld",
  "death_pay": "Lohnnachgenuss (OR 338)",
  "advance": "Vorschuss / Rückzahlung",
} as const;
export type PayLineArt = keyof typeof PAY_LINE_ARTS;

/** Zivilstände einer Ehe (`payroll.MARRIED`) – nur dann gibt es den Ehegatten. */
export const MARRIED = ["married", "registered"] as const;
export type MarriedStatus = (typeof MARRIED)[number];

/** Die Lohnwerte des Bundes je Jahr – fest im Code, nur gezeigt: [Schlüssel, Wort, Wert] (`domain/payroll_federal`). */
export const FEDERAL_RATES: Readonly<Record<string, readonly (readonly [string, string, string])[]>> = {"2026": [["ahv_employee_pct", "AHV/IV/EO Person %", "5.30"], ["ahv_employer_pct", "AHV/IV/EO Firma %", "5.30"], ["alv_employee_pct", "ALV Person %", "1.10"], ["alv_employer_pct", "ALV Firma %", "1.10"], ["alv_ceiling_year", "ALV-Höchstlohn je Jahr", "148200"], ["uvg_ceiling_year", "UVG-Höchstverdienst je Jahr", "148200"], ["allowance_min_wage_month", "Mindestlohn für Familienzulagen je Monat", "630"], ["retiree_allowance_month", "AHV-Freibetrag Rentner je Monat", "1400"], ["low_wage_year", "Geringfügiger Lohn je Jahr", "2500"], ["bvg_entry_threshold_year", "BVG-Eintrittsschwelle je Jahr", "22680"]], "2027": [["ahv_employee_pct", "AHV/IV/EO Person %", "5.30"], ["ahv_employer_pct", "AHV/IV/EO Firma %", "5.30"], ["alv_employee_pct", "ALV Person %", "1.10"], ["alv_employer_pct", "ALV Firma %", "1.10"], ["alv_ceiling_year", "ALV-Höchstlohn je Jahr", "148200"], ["uvg_ceiling_year", "UVG-Höchstverdienst je Jahr", "148200"], ["allowance_min_wage_month", "Mindestlohn für Familienzulagen je Monat", "640"], ["retiree_allowance_month", "AHV-Freibetrag Rentner je Monat", "1400"], ["low_wage_year", "Geringfügiger Lohn je Jahr", "2500"], ["bvg_entry_threshold_year", "BVG-Eintrittsschwelle je Jahr", "23040"]]} as const;

/** Die Rollen – die Rolle ist der Zugang (`policy.ROLES`). */
export const ROLES = ["admin", "employee", "user"] as const;
export type Role = (typeof ROLES)[number];

/** Wer ins ERP darf (`policy.STAFF_ROLES`) – gefragt nur über `record-status.isStaff`. */
export const STAFF_ROLES = ["admin", "employee"] as const;
export type StaffRole = (typeof STAFF_ROLES)[number];

/** Wie ein Entwurf im Prozessbild heisst (`schemas/order.DRAFT_OBJECT_ID`). */
export const DRAFT_OBJECT_ID = 0;

/** `app.schemas.process.PointModel` */
export interface PointModel {
  document: number;
  dim: string;
}

/** `app.schemas.process.CapturePoint` */
export interface CapturePoint {
  key: string;
  label: string;
  type: string;
  target?: number | null;
  tolerance?: number | null;
  unit?: string | null;
  below?: number | null;
  model?: PointModel | null;
}

/** Ein Eintrag einer Tabelle zu einem Schlüssel, der von aussen kommt (Antwort, Entwurf)
 *  – `undefined`, wenn es ihn nicht gibt (auch nicht über den Prototyp). */
export function lookup<K extends string, V>(table: Readonly<Record<K, V>>,
                                            key: string | null | undefined): V | undefined {
  return key != null && Object.prototype.hasOwnProperty.call(table, key)
    ? table[key as K] : undefined;
}
