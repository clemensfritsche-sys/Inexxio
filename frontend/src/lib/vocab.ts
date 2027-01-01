// ⚠ GENERIERT aus backend/app/domain/… – NICHT EDITIEREN.
//   Neu erzeugen: cd backend && python -m scripts.dump_vocab
//
// **Das Vokabular ist eine Quelle, kein Spiegel.** Ein neuer Schlüssel wird ausschliesslich
// im Backend ergänzt. Was die Oberfläche selbst hält (Symbol, Farbwert, Hover-Satz), tippt
// sie gegen die Typen hier (`Record<ChannelKind, …>`) – fehlt ein Eintrag, baut sie nicht.

/** Die Fähigkeiten – eine Liste (`domain/competences`). */
export const COMPETENCES = ["Büro", "Lager", "Bauen", "Schweissen", "Elektrik", "Konstruieren", "Kranprüfung"] as const;
export type Competence = (typeof COMPETENCES)[number];

/** Die Mappe zur Konformität (`domain/conformity`): was es ist, die Fragen zum Umbau, weitere Vorschriften. */
export const CONFORMITY_WORDS = {
  "kind": {"built": "Selbst gebaut", "change": "Umgebaut", "foreign": "Fertige Maschine eines anderen montiert", "service": "Repariert, gleiches Teil oder Service", "partly": "Baugruppe zum Einbau", "no": "Keine Maschine"},
  "change": {"unforeseen": "Der Hersteller hat diesen Umbau nicht vorgesehen", "risk": "Es entsteht eine neue Gefahr oder ein höheres Risiko", "measure": "Darum braucht es eine Schutzeinrichtung mit Eingriff in die Sicherheitssteuerung oder eine Massnahme für Festigkeit oder Standsicherheit"},
  "acts": {"emc": "Elektromagnetische Verträglichkeit", "radio": "Funkanlage", "rohs": "Gefährliche Stoffe in Elektrogeräten"},
} as const;

/** Was wir nicht allein erklären (`domain/conformity.EXCLUDED`). */
export const CONFORMITY_EXCLUDED = "eine Hebebühne für Fahrzeuge, eine Maschine, die Personen hebt, eine Presse mit Handbeschickung, eine Säge für Holz, ein Müllsammelwagen, eine abnehmbare Gelenkwelle, ein Überrollschutz oder ein Bauteil für die Sicherheitssteuerung";

/** Die Wahlen im Inhalt einer Vorlage: Teil → Wert → Wort (`domain/template.WORDS`). */
export const TEMPLATE_WORDS = {
  "pieces": {"none": "Ohne Stück", "new": "Neue Stücke", "existing": "Vorhandene Stücke", "from": "Aus einem Stück"},
  "where": {"here": "Bei uns", "customer": "Beim Kunden", "away": "Auswärts"},
  "sometimes": {"false": "Immer", "true": "Manchmal"},
  "billing": {"none": "Keine Rechnung", "at_end": "Rechnung am Schluss", "offer": "Offerte → Schlussrechnung", "deposit": "Offerte → Anzahlung → Schlussrechnung"},
  "good": {"stock": "Ins Lager", "customer": "Zum Kunden"},
  "papers": {"protocol": "Prüfprotokoll", "conformity": "Konformitätserklärung"},
} as const;

/** Die Wahlen und Wörter des Artikels (E8, `domain/article`): Teil → Wert → Wort. */
export const ARTICLE_WORDS = {
  "trace": {"single": "Einzeln", "lot": "Los", "none": "Ohne"},
  "maturity": {"sample": "Muster", "series": "Serie"},
  "interchange": {"yes": "Ja", "no": "Nein"},
  "previous": {"use_up": "Aufbrauchen", "blocked": "Gesperrt"},
  "state": {"valid": "gültig", "waiting": "wartet auf zweite Person", "use_up": "aufbrauchen", "used_up": "aufgebraucht", "blocked": "gesperrt", "skipped": "nie gültig"},
  "role": {"drawing": "Zeichnung", "cut": "Zuschnitt", "other": "Weitere Datei"},
  "body": {"Stk": "Stück"},
  "fields": {"unit": "Einheit", "trace": "Rückverfolgung", "safety": "Sicherheitsrelevant", "asset": "Betriebsmittel", "maturity": "Reifegrad", "spec": "Spezifikation", "hs_code": "Zolltarifnummer", "origin": "Ursprung", "onshape": "Onshape", "step": "3D-Modell", "files": "Weitere Unterlagen", "conformity": "Konformität"},
} as const;

/** Die Wörter des Stücks (E9, `domain/piece`): Teil → Wert → Wort. */
export const PIECE_WORDS = {
  "origin": {"supplier": "Vom Lieferanten", "customer": "Vom Kunden", "found": "Gefunden"},
  "origin_all": {"supplier": "Vom Lieferanten", "customer": "Vom Kunden", "found": "Gefunden", "made": "Im Auftrag entstanden", "split": "Abgeteilt", "removed": "Ausgebaut"},
  "state": {"free": "frei bei uns", "scrapped": "verschrottet", "blocked": "gesperrt", "in_order": "im Auftrag", "built_in": "verbaut", "person": "bei einer Person", "customer": "beim Kunden", "rented": "vermietet", "elsewhere": "bei uns, nicht frei", "used": "aufgebraucht", "void": "gab es nie"},
  "mark": {"blocked": "Gesperrt", "released": "Sperre aufgehoben", "scrapped": "Verschrottet", "void": "Gab es nie", "cleared": "Rückruf aufgehoben", "restored": "Zurückgenommen"},
  "recall": {"phone": "Telefon", "mail": "Mail", "site": "Vor Ort"},
} as const;

/** Die Wörter der Wiederholung (E15, `domain/loop`): Teil → Wert → Wort. */
export const LOOP_WORDS = {
  "every": {"week": "wöchentlich", "month": "monatlich", "quarter": "vierteljährlich", "half": "halbjährlich", "year": "jährlich"},
} as const;

/** Die Wörter des Schlusses (E13, `domain/finish`): Teil → Wert → Wort. */
export const FINISH_WORDS = {
  "target": {"stock": "Ins Lager", "customer": "Zum Kunden", "stay": "Bleibt bei uns", "back": "Zurück zum Kunden"},
} as const;

/** Die Wörter der Schritte (E10a, `domain/steps`): Teil → Wert → Wort. */
export const STEP_WORDS = {
  "state": {"done": "erledigt", "skipped": "nicht nötig", "next": "ist dran", "later": "später", "check": "wartet auf Prüfung", "confirm": "wartet auf Bestätigung", "rework": "Nacharbeit", "blocked": "gesperrt", "wait": "wartet"},
  "kind": {"done": "erledigt", "skipped": "nicht nötig", "undone": "zurückgenommen"},
} as const;

/** Die Wörter der Prüfpunkte (E11, `domain/checks`, `domain/template`): Teil → Wert → Wort. */
export const CHECK_WORDS = {
  "form": {"yesno": "Ja/Nein", "number": "Zahl", "text": "Text", "photo": "Foto", "signature": "Unterschrift"},
  "by": {"doer": "Wer es macht", "other": "Jemand anderes"},
  "if_bad": {"rework": "Nacharbeiten", "block": "Sperren"},
  "version": {"valid": "gilt", "old": "abgelöst", "waiting": "wartet auf Bestätigung", "skipped": "nie gültig"},
  "deviation": {"early": "vor der Prüfung gemacht", "drop": "Prüfpunkt weggelassen", "skip": "nicht nötig – Prüfpunkte fallen weg", "other": "anders gemacht", "adopt": "neue Fassung übernommen", "keep": "bisherige Fassung behalten", "proof": "ohne Nachweis gemacht – geprüft", "added": "Schritt dazu, nur hier"},
} as const;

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
export const TIME_ICON_NAMES = ["sun", "thermometer", "activity", "shield", "baby", "users", "timer-reset", "calendar-check", "calendar-x", "octagon-alert", "alert-triangle", "file-warning"] as const;
export type TimeIconName = (typeof TIME_ICON_NAMES)[number];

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
  "company_car": {"label": "Geschäftsauto, auch privat", "by": "admin", "keyed": false},
  "qst_tariff": {"label": "Quellensteuer-Tarif", "by": "admin", "keyed": false},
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
  "company_car": {"price": "Kaufpreis ohne MWST"},
  "qst_tariff": {"code": "Tarifcode", "canton": "Kanton"},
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

/** Arten einer Position am Beleg (`money.LINE_KINDS`). */
export const MONEY_LINE_KINDS = {
  "goods": "Ware",
  "work": "Arbeit",
  "service": "Arbeit: nur Planung, Beratung, Schulung",
} as const;
export type MoneyLineKind = keyof typeof MONEY_LINE_KINDS;

/** Der Ort der Arbeit an einem Gegenstand (`vat_place.WORK_PLACES`). */
export const WORK_PLACES = {
  "workshop": "bei INEXXIO",
  "site": "beim Kunden",
} as const;
export type WorkPlace = keyof typeof WORK_PLACES;

/** «Wo und woran?» – die Frage an eine Arbeit mit Bezug zum Ausland (`vat_place.WHERE`): Ort der Arbeit bzw. `service` → Wort und Hilfe. */
export const WORK_WHERE = {
  "workshop": {"label": "bei uns, an einer Maschine oder einem Fahrzeug", "hint": "Service, Reparatur, Prüfung, Umbau bei INEXXIO."},
  "site": {"label": "beim Kunden, an einer Maschine oder Anlage", "hint": "Service, Reparatur, Prüfung, Montage vor Ort."},
  "service": {"label": "nur Planung, Beratung, Schulung", "hint": "Engineering, Pläne, Beratung, Schulung – ohne Arbeit an einem Gegenstand."},
} as const;
export type WorkWhere = keyof typeof WORK_WHERE;

/** «Montieren wir dort?» – ohne Vorgabe (`vat_place.ASSEMBLY`; welche gelten: `assembly_choices`). */
export const ASSEMBLY = {
  "deliver": "nur geliefert",
  "attach": "bei uns fertig gebaut und gelaufen, dort nur aufgestellt",
  "build": "erst beim Kunden zusammengebaut, nicht fest verbunden",
  "install": "fest mit Boden, Gebäude oder Gerät des Kunden verbunden",
} as const;
export type Assembly = keyof typeof ASSEMBLY;

/** Die Lieferbedingungen (Incoterms 2020, `incoterms.INCOTERMS`): Kürzel → Name und Satz. */
export const INCOTERMS = {
  "EXW": {"label": "Ab Werk", "hint": "Der Käufer holt ab. Ab unserer Rampe trägt er Kosten und Risiko."},
  "FCA": {"label": "Frei Frachtführer", "hint": "Wir übergeben dem Transporteur des Käufers. Ab der Übergabe trägt er Kosten und Risiko."},
  "CPT": {"label": "Frachtfrei", "hint": "Wir zahlen den Transport bis zum Zielort – das Risiko geht aber schon bei der Übergabe an den ersten Frachtführer über."},
  "CIP": {"label": "Frachtfrei versichert", "hint": "Wie CPT, und wir zahlen zusätzlich die Transportversicherung."},
  "DAP": {"label": "Geliefert benannter Ort", "hint": "Wir liefern bis zum Ort. Abgeladen wird vom Käufer, den Einfuhrzoll zahlt er."},
  "DPU": {"label": "Geliefert entladen", "hint": "Wie DAP, und wir laden zusätzlich ab."},
  "DDP": {"label": "Geliefert verzollt", "hint": "Wir tragen alles bis zur Tür – inklusive Einfuhrzoll und Einfuhrsteuer."},
  "FAS": {"label": "Frei Längsseite Schiff", "hint": "Nur See-/Binnenschiff. Wir stellen die Ware am Kai neben das Schiff."},
  "FOB": {"label": "Frei an Bord", "hint": "Nur See-/Binnenschiff. Wir bringen die Ware an Bord; ab da trägt der Käufer."},
  "CFR": {"label": "Kosten und Fracht", "hint": "Nur See-/Binnenschiff. Wir zahlen die Seefracht bis zum Zielhafen – das Risiko geht an Bord über."},
  "CIF": {"label": "Kosten, Versicherung, Fracht", "hint": "Wie CFR, zusätzlich mit Versicherung."},
} as const;
export type Incoterm = keyof typeof INCOTERMS;

/** Die Einheiten einer Position, in dieser Reihenfolge – Zeichen → Wort und UN/ECE-Code (`money.UNITS`); die erste ist der Vorschlag. */
export const MONEY_UNITS = {
  "Stk": {"word": "Stück", "code": "H87"},
  "h": {"word": "Stunde", "code": "HUR"},
  "m": {"word": "Meter", "code": "MTR"},
  "m²": {"word": "Quadratmeter", "code": "MTK"},
  "m³": {"word": "Kubikmeter", "code": "MTQ"},
  "kg": {"word": "Kilogramm", "code": "KGM"},
  "l": {"word": "Liter", "code": "LTR"},
  "km": {"word": "Kilometer", "code": "KMT"},
  "Monat": {"word": "Monat", "code": "MON"},
  "Pauschal": {"word": "Pauschal", "code": "LS"},
} as const;
export type MoneyUnit = keyof typeof MONEY_UNITS;

/** Gründe für Preis 0 (R68, `money.ZERO_REASONS`). */
export const ZERO_REASONS = {
  "garantie": "Garantie",
  "kulanz": "Kulanz",
  "muster": "Muster",
  "geschenk": "Geschenk",
} as const;
export type ZeroReason = keyof typeof ZERO_REASONS;

/** Rechnungsarten (`money.INVOICE_KINDS`; E4: Schluss-, Anzahlungs- und Teilrechnung). */
export const INVOICE_KINDS = {
  "invoice": "Schlussrechnung",
  "deposit": "Anzahlungsrechnung",
  "partial": "Teilrechnung",
  "fee": "Rechnung Stornogebühr",
} as const;
export type InvoiceKind = keyof typeof INVOICE_KINDS;

/** Die Steuercodes – Wort und Pflichtsatz auf dem Papier (`money.CODES`; der Satz am Tag sagt der Dienst). */
export const TAX_CODES = {
  "normal": {"word": "Normalsatz", "note": null},
  "reduced": {"word": "Reduziert", "note": null},
  "lodging": {"word": "Beherbergung", "note": null},
  "export": {"word": "Export", "note": "Steuerfreie Ausfuhr (Art. 23 Abs. 2 MWSTG)"},
  "reverse": {"word": "Reverse Charge", "note": "Steuerschuldnerschaft des Leistungsempfängers"},
  "outside": {"word": "Nicht im Inland steuerbar", "note": "Ort der Dienstleistung im Ausland (MWSTG Art. 8 Abs. 1) – nicht im Inland steuerbar"},
  "abroad": {"word": "Lieferung im Ausland", "note": "Ort der Lieferung im Ausland (Art. 7 Abs. 1 Bst. a MWSTG) – in der Schweiz nicht steuerbar."},
  "rent": {"word": "Vermietung", "note": "Vermietung – das Mietobjekt bleibt Eigentum der Vermieterin."},
  "damages": {"word": "Nicht steuerbar (Schadenersatz)", "note": null},
} as const;
export type TaxCode = keyof typeof TAX_CODES;

/** Der Weg einer Zahlung (`money.METHODS`; `online` bucht nur der Zahlungsdienst). */
export const PAYMENT_METHODS = {
  "bank": "Überweisung",
  "cash": "Bar",
  "card": "Karte am Terminal",
  "online": "Online mit Karte",
  "private": "Privat bezahlt",
} as const;
export type PaymentMethod = keyof typeof PAYMENT_METHODS;

/** Der Zustand eines Belegs (`money.STATES`). */
export const MONEY_STATES = {
  "open": "offen",
  "partial": "teilweise",
  "settled": "beglichen",
  "overpaid": "überzahlt",
} as const;
export type MoneyState = keyof typeof MONEY_STATES;

/** Die Wörter der Geldereignisse (`money.EVENT_WORDS`). */
export const MONEY_EVENT_WORDS = {
  "invoice": "Rechnung",
  "deposit": "Anzahlungsrechnung",
  "partial": "Teilrechnung",
  "fee": "Rechnung Stornogebühr",
  "payment": "Zahlung",
  "writeoff": "Ausbuchung",
  "overpayment": "Überzahlung behalten",
  "offset": "Gegenbuchung",
  "credit": "Gutschrift",
  "refund": "Rückzahlung",
  "supplier_invoice": "Lieferantenrechnung",
  "import": "Einfuhr",
  "bank": "Bankbuchung",
  "takeover": "Kauf des Betriebs",
  "vat": "MWST freigegeben",
  "rebook": "Umbuchung",
} as const;
export type MoneyEventKind = keyof typeof MONEY_EVENT_WORDS;

/** Die Stufen eines Belegs (E4, `money.STAGES`, abgeleitet). */
export const MONEY_STAGES = {
  "draft": "Entwurf",
  "offered": "offeriert",
  "accepted": "zugesagt",
  "invoiced": "verrechnet",
  "cancelled": "storniert",
} as const;
export type MoneyStage = keyof typeof MONEY_STAGES;

/** Woher der Kurs eines Geldereignisses in Fremdwährung kommt (E5b-1, `money.RATE_SOURCES`) – Quelle → Hover. */
export const RATE_SOURCES = {
  "ESTV-Monatsmittel": "ESTV-Monatsmittelkurs, publiziert um den 25. des Vormonats",
  "Bank": "Der Betrag, den die Bank in Franken gutschrieb oder belastete",
  "Karte": "Der Betrag in Franken auf dem Beleg des Terminals",
  "Kasse": "Der Betrag in Franken, den die Kasse bei der Barzahlung festhielt",
} as const;
export type RateSource = keyof typeof RATE_SOURCES;

/** In diesen Währungen verkauft das ERP (E5b-1, `money.SALE_CURRENCIES`). */
export const SALE_CURRENCIES = {
  "CHF": "CHF",
  "EUR": "EUR",
} as const;
export type SaleCurrency = keyof typeof SALE_CURRENCIES;

/** Die Ursprungsländer, die eine Ware mit Ausfuhr zuerst anbietet (E5b-2, `money.ORIGIN_FIRST`) – jedes andere über «andere …»; ohne Vorbelegung. */
export const ORIGIN_FIRST = {
  "CH": "CH",
  "DE": "DE",
  "AT": "AT",
  "IT": "IT",
  "FR": "FR",
} as const;
export type OriginFirst = keyof typeof ORIGIN_FIRST;

/** Was die Zolltarifnummer verlangt (E5b-2, `hs.RULE`) – der Satz im Hover des Feldes. */
export const HS_RULE = "6 bis 8 Ziffern, mit oder ohne Punkt, z. B. 8306.29";

/** Die drei Formen einer Gutschrift (E5a, `money.CREDIT_MODES`). */
export const CREDIT_MODES = {
  "whole": "Ganze Rechnung",
  "lines": "Je Position",
  "rates": "Betrag je Satz",
} as const;
export type CreditMode = keyof typeof CREDIT_MODES;

/** Der Rechtsgrund der Stornogebühr (E5 Runde 2, `money.FEE_KINDS`): Vergütung mit dem Code der Leistung · Annullierungsentschädigung ohne MWST. */
export const FEE_KINDS = {
  "remuneration": "Vergütung erbrachter Leistung",
  "damages": "Annullierungsentschädigung",
} as const;
export type FeeKind = keyof typeof FEE_KINDS;

/** Der Stand einer Rechnung (E5a, `money.INVOICE_STATES`, `money.invoice_state`). */
export const INVOICE_STATES = {
  "overdue": "überfällig",
  "open": "offen",
  "settled": "beglichen",
  "credited": "gutgeschrieben",
  "replaced": "ersetzt",
} as const;
export type InvoiceState = keyof typeof INVOICE_STATES;

/** Die Eigentumswahl am Beleg (R15, `money.OWNERSHIP`). */
export const OWNERSHIP = {
  "party": "geht an die Partei",
  "us": "bleibt bei uns",
} as const;
export type Ownership = keyof typeof OWNERSHIP;

/** Wie eine Zusage kam (`money.ACCEPT_WAYS`; `link` nur über /dokument). */
export const ACCEPT_WAYS = {
  "link": "per Link",
  "mail": "per Mail",
  "phone": "am Telefon",
  "letter": "per Brief",
  "site": "vor Ort",
} as const;
export type AcceptWay = keyof typeof ACCEPT_WAYS;

/** Warum eine Offerte abgelehnt wurde (`money.REJECT_REASONS`, freiwillig). */
export const REJECT_REASONS = {
  "price": "Preis",
  "date": "Termin",
  "competitor": "anderer Anbieter",
  "postponed": "verschoben",
  "other": "anderer Grund",
} as const;
export type RejectReason = keyof typeof REJECT_REASONS;

/** Ob sich eine Offerte annehmen lässt (`money.OFFER_STATES`). */
export const OFFER_STATES = {
  "open": "Die Offerte lässt sich annehmen.",
  "accepted": "Die Offerte ist angenommen.",
  "rejected": "Die Offerte ist abgelehnt.",
  "superseded": "Die Offerte ist durch eine neuere ersetzt.",
  "changed": "Die Offerte gilt nicht mehr – die Positionen haben sich seither geändert.",
  "expired": "Die Offerte ist abgelaufen.",
  "cancelled": "Der Auftrag ist storniert – die Offerte lässt sich nicht mehr annehmen.",
} as const;
export type OfferState = keyof typeof OFFER_STATES;

/** Vorschläge für den Grund einer Ausbuchung (`money.WRITEOFF_REASONS`, frei änderbar). */
export const WRITEOFF_REASONS = ["Skonto", "Rundung", "Kulanz", "Uneinbringlich"] as const;
export type WriteoffReason = (typeof WRITEOFF_REASONS)[number];

/** Die Kostenarten an der Gesellschaft (E6-1, `cost_kinds.KINDS`, vorläufig) – Schlüssel → Wort, Hover, ob stillgelegt und ob MWST darauf stehen kann. */
export const COST_KINDS = {
  "material": {"word": "Material und Waren", "hint": "Material und Handelsware, die an keinem Auftrag hängt", "retired": false, "vat": true},
  "subcontract": {"word": "Fremdarbeiten", "hint": "Arbeiten Dritter für unsere Leistungen (Verzinken, Laser, Prüfstelle)", "retired": false, "vat": true},
  "rent": {"word": "Miete und Nebenkosten", "hint": "Halle, Büro, Parkplätze, Nebenkosten", "retired": false, "vat": true},
  "repair": {"word": "Unterhalt und Reparaturen", "hint": "Maschinen, Werkzeug, Einrichtung, Gebäude", "retired": false, "vat": true},
  "leasing": {"word": "Leasing", "hint": "Leasing von Maschinen und Geräten", "retired": false, "vat": true},
  "vehicle": {"word": "Fahrzeuge", "hint": "Service, Treibstoff, Abgaben, Leasing der Fahrzeuge", "retired": false, "vat": true},
  "insurance": {"word": "Versicherungen und Gebühren", "hint": "Sachversicherungen, Haftpflicht, Bewilligungen, Gebühren – AHV, Unfall (Suva) und Pensionskasse gehören zu «Sozialversicherungen»", "retired": false, "vat": true},
  "social": {"word": "Sozialversicherungen (AHV, Unfall, PK)", "hint": "Rechnungen von Ausgleichskasse, Suva, Pensionskasse, Familienkasse – die Kosten stehen schon im Lohnlauf, die Rechnung gleicht die Schuld aus, ohne MWST", "retired": false, "vat": false},
  "energy": {"word": "Energie und Entsorgung", "hint": "Strom, Gas, Wasser, Entsorgung", "retired": false, "vat": true},
  "office": {"word": "Büro und Kommunikation", "hint": "Büromaterial, Telefon, Internet, Porto", "retired": false, "vat": true},
  "it": {"word": "Informatik und Software", "hint": "Software-Abos (Onshape, Google), Hardware unter CHF 1'000", "retired": false, "vat": true},
  "advice": {"word": "Treuhand und Beratung", "hint": "Treuhand, Prüfung der Jahresrechnung, Recht, Beratung", "retired": false, "vat": true},
  "marketing": {"word": "Werbung", "hint": "Website, Inserate, Messen, Werbegeschenke", "retired": false, "vat": true},
  "staff_other": {"word": "Weiterbildung und Personal", "hint": "Kurse, Personalsuche, Arbeitskleider", "retired": false, "vat": true},
  "asset": {"word": "Anschaffung (Anlage)", "hint": "Maschine, Fahrzeug, Einrichtung ab CHF 1'000 – wird aktiviert", "retired": false, "vat": true},
  "other": {"word": "Übriges", "hint": "Was in keine Art passt – der Treuhänder ordnet zu", "retired": false, "vat": true},
} as const;
export type CostKind = keyof typeof COST_KINDS;

/** Die Steuersätze auf einer Lieferantenrechnung (E6-1, `money.PURCHASE_CODES`). */
export const PURCHASE_CODES = {
  "normal": "Normalsatz",
  "reduced": "Reduziert",
  "lodging": "Beherbergung",
  "none": "Ohne MWST",
  "acquisition": "Bezugsteuer",
  "import": "Einfuhrsteuer",
} as const;
export type PurchaseCode = keyof typeof PURCHASE_CODES;

/** Die Sätze der Inlandcodes je Stichtag (`money.RATES`) – nur zur Anzeige «Normalsatz 8.1 %» am Tag der Lieferantenrechnung; gerechnet wird am Server. */
export const PURCHASE_RATES = {
  "2018-01-01": {"normal": "7.7", "reduced": "2.5", "lodging": "3.7"},
  "2024-01-01": {"normal": "8.1", "reduced": "2.6", "lodging": "3.8"},
} as const;

/** Die Art einer Position einer Lieferantenrechnung (E6-1, `money.BILL_KINDS`). */
export const BILL_KINDS = {
  "goods": "Ware",
  "cost": "Kosten",
  "landed": "Bezugskosten",
} as const;
export type BillKind = keyof typeof BILL_KINDS;

/** Der Stand einer Lieferantenrechnung bzw. eines Lieferanten (E6-1, `money.EXPENSE_STATES`). */
export const EXPENSE_STATES = {
  "due": "fällig",
  "open": "offen",
  "paid": "bezahlt",
  "overpaid": "überzahlt",
  "credit": "Gutschrift",
} as const;
export type ExpenseState = keyof typeof EXPENSE_STATES;

/** Die Fragen zum Anhang der Jahresrechnung (Buchhaltung 4, `year.QUESTIONS`, OR 959c). */
export const YEAR_QUESTIONS = {
  "leasing": {"ask": "Läuft ein Leasing oder Mietvertrag noch länger als zwölf Monate?", "word": "Langfristige Leasing- und Mietverträge"},
  "pledged": {"ask": "Ist etwas verpfändet oder unter Eigentumsvorbehalt gekauft?", "word": "Verpfändete Aktiven und Eigentumsvorbehalt"},
  "liable": {"ask": "Haftet die Firma für Schulden anderer (Bürgschaft)?", "word": "Sicherheiten für Schulden Dritter"},
  "dispute": {"ask": "Gibt es Streit oder Forderungen gegen die Firma, die noch in keiner Zahl stehen?", "word": "Eventualverbindlichkeiten"},
  "shares": {"ask": "Besitzt die Firma Anteile an anderen Firmen oder eigene Stammanteile?", "word": "Beteiligungen und eigene Anteile"},
  "pension": {"ask": "Schuldet die Firma der Pensionskasse am Jahresende etwas? Wenn ja, wie viel?", "word": "Verbindlichkeiten gegenüber Vorsorgeeinrichtungen"},
  "special": {"ask": "Gab es etwas Einmaliges oder aus Vorjahren?", "word": "Einmaliges und Periodenfremdes"},
  "reserves": {"ask": "Wurden stille Reserven aufgelöst (sagt der Treuhänder)?", "word": "Aufgelöste stille Reserven"},
  "after": {"ask": "Ist seit dem Jahresende etwas Wichtiges geschehen?", "word": "Wesentliche Ereignisse nach dem Bilanzstichtag"},
  "doubt": {"ask": "Ist unsicher, ob es die Firma in zwölf Monaten noch gibt?", "word": "Unsicherheit über die Fortführung der Firma"},
} as const;
export type YearQuestion = keyof typeof YEAR_QUESTIONS;

/** Vollzeitstellen im Jahresdurchschnitt (`year.STAFF`). */
export const YEAR_STAFF = {
  "10": "nicht über 10",
  "50": "über 10, nicht über 50",
  "250": "über 50, nicht über 250",
} as const;
export type YearStaff = keyof typeof YEAR_STAFF;

/** Die Zeilen über Neujahr (`year.ROWS`): Wort und Beispiele. */
export const YEAR_ROWS = {
  "late": {"word": "Kosten im alten Jahr, Rechnung kommt im neuen", "text": "Strom Dezember, Treuhand für den Abschluss, Ware da ohne Rechnung"},
  "prepaid": {"word": "Schon bezahlt, gilt fürs neue Jahr", "text": "Versicherung oder Miete, die ins neue Jahr reicht"},
  "unbilled": {"word": "Arbeit geliefert, noch nicht verrechnet", "text": "Im Dezember fertig, die Rechnung geht im Januar hinaus"},
  "ahead": {"word": "Schon verrechnet, gilt fürs neue Jahr", "text": "Miete für Januar, Garantieverlängerung"},
} as const;
export type YearRow = keyof typeof YEAR_ROWS;

/** Die Klassen der Anlagen (E14, `assets.CLASSES`): Wort und höchster Satz in Prozent vom Anschaffungswert im Jahr (die Hälfte des Merkblatts A der ESTV). */
export const ASSET_CLASSES = {
  "machine": {"word": "Maschine, Apparat", "rate": "15"},
  "trailer": {"word": "Anhänger", "rate": "15"},
  "vehicle": {"word": "Motorfahrzeug", "rate": "20"},
  "it": {"word": "Büromaschine, Computer, Software", "rate": "20"},
  "measuring": {"word": "Mess- und Prüfgerät", "rate": "20"},
  "tool": {"word": "Werkzeug, Gerät, Gerüst", "rate": "22.5"},
  "furniture": {"word": "Mobiliar, Einrichtung", "rate": "12.5"},
  "building": {"word": "Gewerbebau (ohne Land)", "rate": "4"},
} as const;
export type AssetClass = keyof typeof ASSET_CLASSES;

/** Konten bei Anbietern (U117, `domain/logins`): Anmeldung über, zweite Bestätigung. */
export const LOGIN_WORDS = {
  "via": {"password": "Passwort", "passkey": "Passkey", "google": "Google", "apple": "Apple", "swissid": "SwissID", "mail_link": "Link per E-Mail", "other": "Eigenes Verfahren"},
  "second": {"sms": "SMS oder Anruf", "app": "Code aus App", "device": "Bestätigung am Handy", "key": "Sicherheitsschlüssel", "mail": "Code per E-Mail", "none": "Keine"},
} as const;

/** Wo Telefonnummer und zweite Bestätigung entfallen, und was am Handy hängt (`domain/logins`). */
export const LOGIN_RULES = {
  "elsewhere": ["google", "apple", "swissid"],
  "without_second": ["google", "apple", "swissid", "passkey"],
  "on_phone": ["sms", "app", "device"],
} as const;

/** Ab diesem Nettowert (CHF) ist ein Betriebsmittel eine Anlage (`assets.LIMIT`). */
export const ASSET_LIMIT = 1000;

/** Eine Tondatei, die sich abschreiben lässt (`audio.ENDINGS`). */
export const AUDIO_ENDINGS = ["m4a", "mp3", "wav", "ogg", "opus", "aac", "flac"] as const;
export type AudioEnding = (typeof AUDIO_ENDINGS)[number];

/** So gross darf eine Tondatei sein, in MB (`audio.MAX_MB`). */
export const AUDIO_MAX_MB = 14;

/** So gross darf eine Datei sein, in MB (`attachments.MAX_FILE_BYTES`). */
export const FILE_MAX_MB = 30;

/** Die Rollen – die Rolle ist der Zugang (`policy.ROLES`). */
export const ROLES = ["admin", "employee", "user"] as const;
export type Role = (typeof ROLES)[number];

/** Wer ins ERP darf (`policy.STAFF_ROLES`) – gefragt nur über `record-status.isStaff`. */
export const STAFF_ROLES = ["admin", "employee"] as const;
export type StaffRole = (typeof STAFF_ROLES)[number];

/** Ein Eintrag einer Tabelle zu einem Schlüssel, der von aussen kommt (Antwort, Entwurf)
 *  – `undefined`, wenn es ihn nicht gibt (auch nicht über den Prototyp). */
export function lookup<K extends string, V>(table: Readonly<Record<K, V>>,
                                            key: string | null | undefined): V | undefined {
  return key != null && Object.prototype.hasOwnProperty.call(table, key)
    ? table[key as K] : undefined;
}
