// GENERIERT von scripts/pay-schema.mjs aus backend/openapi.json – nicht von Hand ändern
// (`npm run generate:types`). Die Beschreibungen sind die des Backends (`domain/payroll.Rates`,
// `domain/staff_facts`).

interface SchemaField {
  readonly key: string;
  readonly type: 'string' | 'number' | 'integer' | 'boolean' | 'date' | 'list';
  readonly required: boolean;
  readonly description: string;
  readonly enum?: readonly string[];
  readonly min?: number;
  readonly max?: number;
  readonly maxLength?: number;
  readonly pattern?: string;
  readonly maxItems?: number;
  /** Woraus das Feld wählt (`x-pick`): ein Land, ein Kanton, ein Dokument im Pflichtfeld `docField`. */
  readonly pick?: 'country' | 'canton' | 'document';
  readonly docField?: string;
}

/** Die Sätze einer eigenen Gesellschaft – in der Reihenfolge des Backends. */
export const RATE_FIELDS = [
  {
    "key": "normal_weekly_minutes",
    "type": "integer",
    "required": true,
    "description": "Normalarbeitszeit bei 100 % in Minuten je Woche laut Arbeitsverträgen bzw. Personalreglement (35–45 h; Höchstarbeitszeit ArG 45 h), z. B. 2550 (42.5 h).",
    "min": 2100,
    "max": 2700
  },
  {
    "key": "admin_cost_pct",
    "type": "number",
    "required": true,
    "description": "Verwaltungskosten aus der Beitragsverfügung der Ausgleichskasse – in Prozent der gesamten AHV/IV/EO-Beiträge (Person und Firma), nicht des Lohns. In Prozent (0.00–5.00), z. B. 1.80.",
    "min": 0,
    "max": 5
  },
  {
    "key": "fak_pct",
    "type": "number",
    "required": true,
    "description": "Beitrag an die Familienausgleichskasse (nur Firma, Basis AHV-Lohn) aus deren Verfügung. In Prozent (0.00–4.00), z. B. 1.60.",
    "min": 0,
    "max": 4
  },
  {
    "key": "uvg_bu_pct",
    "type": "number",
    "required": true,
    "description": "Berufsunfall-Prämie (Firma) aus der Prämienverfügung der Suva. In Prozent (0.00–15.00), z. B. 0.90.",
    "min": 0,
    "max": 15
  },
  {
    "key": "uvg_nbu_pct",
    "type": "number",
    "required": true,
    "description": "Nichtberufsunfall-Prämie aus der Prämienverfügung der Suva; zieht der Lohn der Person ab. In Prozent (0.00–5.00), z. B. 1.25.",
    "min": 0,
    "max": 5
  },
  {
    "key": "uvg_nbu_pct_female",
    "type": "number",
    "required": false,
    "description": "Nur wenn die Suva für Frauen einen eigenen NBU-Satz verfügt; leer = derselbe Satz. In Prozent (0.00–5.00), z. B. 1.40.",
    "min": 0,
    "max": 5
  },
  {
    "key": "allowance_child",
    "type": "number",
    "required": true,
    "description": "Kinderzulage je Monat im Kanton der Gesellschaft – Familienzulagengesetz TG / Merkblatt FAK. In Franken (200–500), z. B. 215.",
    "min": 200,
    "max": 500
  },
  {
    "key": "allowance_education",
    "type": "number",
    "required": true,
    "description": "Ausbildungszulage je Monat – TG FamZG §1a. In Franken (250–600), z. B. 280.",
    "min": 250,
    "max": 600
  },
  {
    "key": "ahv_akonto_monthly",
    "type": "boolean",
    "required": true,
    "description": "Akonto monatlich laut Verfügung der Ausgleichskasse (bei Lohnsumme über 200'000 im Jahr), sonst vierteljährlich, z. B. true."
  },
  {
    "key": "ahv_account_number",
    "type": "string",
    "required": true,
    "description": "Abrechnungsnummer bei der Ausgleichskasse, aus der Anschlussverfügung, z. B. «100.123».",
    "maxLength": 30
  },
  {
    "key": "suva_customer_number",
    "type": "string",
    "required": true,
    "description": "Kundennummer der Suva, aus der Police, z. B. «1234-56789.0».",
    "maxLength": 30
  },
  {
    "key": "pk_contract_number",
    "type": "string",
    "required": false,
    "description": "Vertragsnummer der Pensionskasse (freiwillig), z. B. «PK-4711».",
    "maxLength": 30
  },
  {
    "key": "ahv_fund_name",
    "type": "string",
    "required": false,
    "description": "Name der AHV-Ausgleichskasse (freiwillig, für die Abmeldung beim Austritt), z. B. «Ausgleichskasse Thurgau».",
    "maxLength": 80
  },
  {
    "key": "fak_fund_name",
    "type": "string",
    "required": false,
    "description": "Name der Familienausgleichskasse (freiwillig, für die Abmeldung beim Austritt), z. B. «Familienausgleichskasse Thurgau».",
    "maxLength": 80
  },
  {
    "key": "pk_name",
    "type": "string",
    "required": false,
    "description": "Name der Pensionskasse (freiwillig; im Arbeitsvertrag Ziffer 20 und für die Abmeldung), z. B. «Sammelstiftung BVG der Allianz Suisse».",
    "maxLength": 80
  },
  {
    "key": "qst",
    "type": "list",
    "required": false,
    "description": "Quellensteuer je Kanton, mit dem abgerechnet wird (dem Wohnkanton der Person, Art. 107 DBG): Abrechnungsnummer, Periode, Frist. Die Bezugsprovision steht in der Tarifdatei. Pflicht für den Wohnkanton jeder Person mit Quellensteuer, z. B. [{\"canton\": \"SG\", \"period\": \"quarterly\", \"deadline_days\": 15}].",
    "maxItems": 26
  },
  {
    "key": "expense_rules_approved_on",
    "type": "date",
    "required": false,
    "description": "Datum der Genehmigung des Spesenreglements durch die Steuerverwaltung TG – nur dann sind Pauschalspesen möglich; leer = kein genehmigtes Reglement, z. B. 2026-11-30."
  },
  {
    "key": "expense_rules_document_id",
    "type": "integer",
    "required": false,
    "description": "Objektnummer des Dokuments mit der Genehmigung – Pflicht, wenn das Datum gesetzt ist."
  }
] as const satisfies readonly SchemaField[];

/** Eine Zeile der Quellensteuer in den Sätzen (`Rates.qst`): ein Kanton, mit dem abgerechnet wird. */
export const QST_CANTON_FIELDS = [
  {
    "key": "canton",
    "type": "string",
    "required": true,
    "description": "Kanton, mit dem abgerechnet wird (Kürzel), z. B. SG.",
    "maxLength": 2
  },
  {
    "key": "debtor_number",
    "type": "string",
    "required": false,
    "description": "Abrechnungsnummer (SG: «Pers.-Nr.» des Arbeitgebers, kommt mit der ersten Tarifeinstufung; bis dahin leer), z. B. CHE123456789.",
    "maxLength": 30
  },
  {
    "key": "period",
    "type": "string",
    "required": true,
    "description": "Abrechnungsperiode laut Kanton – SG: vierteljährlich unter 10 Personen mit Quellensteuer (Formular 51.2.11), z. B. quarterly.",
    "enum": [
      "monthly",
      "quarterly"
    ]
  },
  {
    "key": "deadline_days",
    "type": "integer",
    "required": true,
    "description": "Frist in Tagen nach Ende der Periode – SG: 15, z. B. 15.",
    "min": 1,
    "max": 90
  }
] as const satisfies readonly SchemaField[];

/** Eine Zeile von Hand (`POST /erp/records/{nr}/pay/lines`). */
export const PAY_LINE_FIELDS = [
  {
    "key": "month",
    "type": "string",
    "required": true,
    "description": "Der Monat, JJJJ-MM (ab 2027-01).",
    "pattern": "^20[0-9]{2}-(0[1-9]|1[0-2])$"
  },
  {
    "key": "art",
    "type": "string",
    "required": true,
    "description": "Die Lohnart: 'bonus' = Bonus / Gratifikation; 'back_pay' = Nachzahlung laufendes Jahr; 'back_pay_prior' = Nachzahlung Vorjahr; 'correction' = Korrektur (Lohn); 'allowance_back_pay' = Nachzahlung Familienzulage; 'accident_allowance' = Unfalltaggeld; 'death_pay' = Lohnnachgenuss (OR 338); 'advance' = Vorschuss / Rückzahlung.",
    "enum": [
      "bonus",
      "back_pay",
      "back_pay_prior",
      "correction",
      "allowance_back_pay",
      "accident_allowance",
      "death_pay",
      "advance"
    ]
  },
  {
    "key": "amount",
    "type": "string",
    "required": true,
    "description": "Betrag in CHF, z. B. 500.00 (eine Korrektur auch negativ).",
    "maxLength": 16,
    "pattern": "^-?[0-9]+(\\.[0-9]{1,2})?$"
  },
  {
    "key": "reason",
    "type": "string",
    "required": true,
    "description": "Der Grund – steht auf der Abrechnung nicht, im Log schon.",
    "maxLength": 300
  }
] as const satisfies readonly SchemaField[];

/** Die Anstellung (ein Vertrag der Zeiterfassung, mit Lohn) – `POST /erp/time/{nr}/contracts`. */
export const CONTRACT_FIELDS = [
  {
    "key": "valid_from",
    "type": "date",
    "required": true,
    "description": "Gilt ab diesem Tag (JJJJ-MM-TT) – zurück nur, solange der Lohn dieses Tages nicht abgerechnet ist."
  },
  {
    "key": "weekly_minutes",
    "type": "integer",
    "required": true,
    "description": "Sollzeit je Woche in Minuten (mindestens 1), z. B. 2040 (= 34 h; das Pensum folgt aus der Normalarbeitszeit der Gesellschaft). Ein Austritt ist kein Vertrag, sondern die Kündigung.",
    "min": 1
  },
  {
    "key": "workdays",
    "type": "list",
    "required": false,
    "description": "Arbeitstage: 0 = Montag … 6 = Sonntag."
  },
  {
    "key": "vacation_weeks",
    "type": "number",
    "required": false,
    "description": "Ferienwochen je Jahr, mindestens gesetzlich (OR 329a: 4, bis zum 20. Geburtstag 5); leer = Gesetz, z. B. 5."
  },
  {
    "key": "monthly_wage",
    "type": "number",
    "required": false,
    "description": "Effektiver Monatslohn brutto beim vereinbarten Pensum, ohne 13., auf 5 Rappen, höchstens 100'000.00 – Pflicht, z. B. 5360.00."
  },
  {
    "key": "function",
    "type": "string",
    "required": false,
    "description": "Funktion laut Vertrag (1–80 Zeichen), Pflicht mit Lohn, z. B. Fahrzeugschlosser.",
    "maxLength": 80
  },
  {
    "key": "thirteenth",
    "type": "boolean",
    "required": false,
    "description": "Vertraglicher 13. Monatslohn (im Dezember, anteilig bei Ein- und Austritt); leer = ja."
  },
  {
    "key": "flat_expenses",
    "type": "number",
    "required": false,
    "description": "Pauschalspesen je Monat laut genehmigtem Spesenreglement (0.05–5'000.00, auf 5 Rappen), z. B. 150.00 – nur, wenn die Sätze der Gesellschaft ein genehmigtes Reglement nennen."
  },
  {
    "key": "flat_expenses_kind",
    "type": "string",
    "required": false,
    "description": "Art der Pauschale für den Lohnausweis, nur mit Betrag: small = Klein- und Repräsentationsspesen (Ziffer 13.2.1, nur für leitende Angestellte und Aussendienst, Wegleitung Rz 56), car = Auto (13.2.2, wer das Privatauto oft geschäftlich fährt, Rz 57), other = übrige (13.2.3, z. B. Homeoffice; eine Pauschale, die alle bekommen, Rz 58).",
    "enum": [
      "small",
      "car",
      "other"
    ]
  },
  {
    "key": "probation_months",
    "type": "integer",
    "required": false,
    "description": "Probezeit in Monaten (0–3), nur am ersten Vertrag des Arbeitsverhältnisses; leer = 3. Gilt nur mit unterschriebenem Arbeitsvertrag, sonst 1 Monat (OR 335b Abs. 2); Frist darin fest 7 Tage, z. B. 3.",
    "min": 0,
    "max": 3
  },
  {
    "key": "service_from",
    "type": "date",
    "required": false,
    "description": "Dienstjahre zählen ab (≤ Stichtag) – Pflicht am ersten Vertrag mit Lohn; bei Übernahme der Eintritt bei Steiner, z. B. 2015-06-01."
  },
  {
    "key": "ahv_allowance_waived",
    "type": "boolean",
    "required": false,
    "description": "Verzicht auf den AHV-Freibetrag nach dem Referenzalter (Beiträge auf dem ganzen Lohn) – zählt erst ab dem Referenzalter; leer = nein."
  },
  {
    "key": "overtime_included",
    "type": "boolean",
    "required": false,
    "description": "Höhere leitende Tätigkeit: Überstunden sind mit dem Lohn abgegolten, ein Stundenkonto läuft nicht (gestempelt wird weiter, für die Kosten der Aufträge) – nur, wer den Betrieb wirklich führt (ArG Art. 3 lit. d); gilt erst mit unterschriebenem Vertrag (OR 321c Abs. 3); leer = nein."
  },
  {
    "key": "replaces_id",
    "type": "integer",
    "required": false,
    "description": "Id des Vertrags, den dieser berichtigt – nur solange der Lohn ab seinem Stichtag nicht abgerechnet ist; der berichtigte gilt dann nie."
  }
] as const satisfies readonly SchemaField[];

/** Je Art einer Personalangabe die Felder ihres Werts. */
export const STAFF_FACT_FIELDS = {
  "ahv_nr": [
    {
      "key": "number",
      "type": "string",
      "required": true,
      "description": "Die 13-stellige AHV-Nummer von der Krankenkassen- oder AHV-Karte, z. B. 756.9217.0769.85."
    }
  ],
  "allowance": [
    {
      "key": "kind",
      "type": "string",
      "required": true,
      "description": "Art laut Verfügung der Familienausgleichskasse: child (Kinderzulage), education (Ausbildungszulage) oder difference (Differenzzahlung), z. B. child. Endet die Zulage, wird die Angabe beendet.",
      "enum": [
        "child",
        "education",
        "difference"
      ]
    },
    {
      "key": "amount",
      "type": "number",
      "required": false,
      "description": "Differenzbetrag je Monat laut Verfügung (nur bei difference), z. B. 15.00.",
      "min": 0.05,
      "max": 1000
    },
    {
      "key": "until",
      "type": "date",
      "required": false,
      "description": "Letzter Tag laut Verfügung, nur wenn sie früher endet als das Gesetz – leer: die Kinderzulage endet von selbst im Monat des 16. Geburtstags (erwerbsunfähig des 20.), die Ausbildungszulage spätestens im Monat des 25.; z. B. 2031-05-31."
    },
    {
      "key": "disabled",
      "type": "boolean",
      "required": false,
      "description": "Kind ist erwerbsunfähig (Kinderzulage bis 20), z. B. false."
    },
    {
      "key": "document_id",
      "type": "integer",
      "required": false,
      "description": "Objektnummer des Dokuments mit der Verfügung der FAK (Feld staff.allowance).",
      "pick": "document",
      "docField": "staff.allowance"
    }
  ],
  "bvg": [
    {
      "key": "employee",
      "type": "number",
      "required": true,
      "description": "Anteil der Person je Monat laut Beitragsliste der Pensionskasse (auf den Rappen), z. B. 312.40.",
      "min": 0,
      "max": 5000
    },
    {
      "key": "employer",
      "type": "number",
      "required": true,
      "description": "Anteil der Firma je Monat laut Beitragsliste, z. B. 368.15.",
      "min": 0,
      "max": 10000
    },
    {
      "key": "provisional",
      "type": "boolean",
      "required": true,
      "description": "Vorläufig (Liste fehlt noch, z. B. Betrag des Vorjahres übernommen) – die Aufgabe bleibt, bis der echte Betrag eingetragen ist, z. B. true."
    }
  ],
  "child": [
    {
      "key": "first_name",
      "type": "string",
      "required": true,
      "description": "Vorname des Kindes, z. B. Lea.",
      "maxLength": 60
    },
    {
      "key": "last_name",
      "type": "string",
      "required": true,
      "description": "Name des Kindes, z. B. Muster.",
      "maxLength": 60
    },
    {
      "key": "born",
      "type": "date",
      "required": true,
      "description": "Geburtsdatum, z. B. 2015-05-04."
    },
    {
      "key": "country",
      "type": "string",
      "required": true,
      "description": "Land, in dem das Kind wohnt – für die Familienzulagen, z. B. CH.",
      "pick": "country"
    },
    {
      "key": "ahv_nr",
      "type": "string",
      "required": false,
      "description": "AHV-Nummer des Kindes (für den Antrag an die Familienausgleichskasse), z. B. 756.1234.5678.97."
    },
    {
      "key": "relation",
      "type": "string",
      "required": true,
      "description": "Eigenes Kind, Stiefkind oder Pflegekind, z. B. own.",
      "enum": [
        "own",
        "step",
        "foster"
      ]
    }
  ],
  "church": [
    {
      "key": "member",
      "type": "boolean",
      "required": true,
      "description": "Mitglied einer Landeskirche (evangelisch-reformiert, römisch-katholisch, christkatholisch) – das ergibt bei der Quellensteuer den Buchstaben Y, sonst N, z. B. true."
    }
  ],
  "civil_status": [
    {
      "key": "status",
      "type": "string",
      "required": true,
      "description": "Zivilstand ab dem Datum des Ereignisses (Heirat, Scheidung …): single (ledig), married (verheiratet), registered (eingetragene Partnerschaft), separated (getrennt), divorced (geschieden), dissolved (aufgelöste Partnerschaft) oder widowed (verwitwet), z. B. married.",
      "enum": [
        "single",
        "married",
        "registered",
        "separated",
        "divorced",
        "dissolved",
        "widowed"
      ]
    }
  ],
  "company_car": [
    {
      "key": "price",
      "type": "number",
      "required": true,
      "description": "Kaufpreis des Geschäftsautos ohne MWST (bei Leasing: der Barkaufpreis im Vertrag), z. B. 43000.00 – die Person fährt es auch privat, ohne dafür zu bezahlen. Der Lohn rechnet daraus 0.9 % je Monat, mindestens CHF 150 (Lohnausweis Ziffer 2.2, MWST inbegriffen). Gibt sie das Auto zurück, wird die Angabe beendet.",
      "min": 1000,
      "max": 500000
    }
  ],
  "iban": [
    {
      "key": "iban",
      "type": "string",
      "required": true,
      "description": "IBAN des eigenen Lohnkontos in der Schweiz oder in Liechtenstein, z. B. CH93 0076 2011 6238 5295 7."
    },
    {
      "key": "holder",
      "type": "string",
      "required": false,
      "description": "Kontoinhaber, wenn es nicht der eigene Name ist, z. B. Anna Muster-Keller.",
      "maxLength": 70
    }
  ],
  "nationality": [
    {
      "key": "countries",
      "type": "list",
      "required": true,
      "description": "Alle Staatsangehörigkeiten (ISO-2), die erste ist die, die im Pass steht – mit Schweizer Pass ist keine Bewilligung nötig, z. B. [\"CH\", \"IT\"].",
      "pick": "country",
      "maxItems": 3
    }
  ],
  "notice": [
    {
      "key": "by",
      "type": "string",
      "required": true,
      "description": "Wie das Arbeitsverhältnis endet: employee (die Person kündigt), company (die Firma kündigt), mutual (Aufhebungsvertrag), fixed_end (befristet) oder death (Tod), z. B. company. Der Stichtag ist der Tag, an dem die Kündigung zuging (bei Einschreiben: erster möglicher Abholtag), z. B. 2027-06-15 – nie in der Zukunft.",
      "enum": [
        "employee",
        "company",
        "mutual",
        "fixed_end",
        "death"
      ]
    },
    {
      "key": "immediate",
      "type": "boolean",
      "required": false,
      "description": "Fristlos aus wichtigem Grund (OR 337) – nur bei employee oder company, z. B. false."
    },
    {
      "key": "requested_exit",
      "type": "date",
      "required": false,
      "description": "Termin, den die Kündigung nennt bzw. der vereinbart ist (Aufhebung, Befristung, Todestag); leer = frühester zulässiger. Pflicht bei mutual, fixed_end oder death, z. B. 2027-08-31."
    },
    {
      "key": "bans_checked",
      "type": "boolean",
      "required": false,
      "description": "Geprüft: keine Schwangerschaft, kein Betreuungsurlaub, kein Einsatz in einer Hilfsaktion des Bundes (OR 336c Abs. 1 lit. c–d) – das ERP kennt diese Zeiten nicht. Pflicht true bei company, nicht fristlos, nach der Probezeit; gespeichert wird nur das Häkchen, z. B. true."
    },
    {
      "key": "document_id",
      "type": "integer",
      "required": false,
      "description": "Objektnummer des Dokuments: das Kündigungsschreiben bzw. der von Hand unterschriebene Aufhebungsvertrag (Pflicht bei mutual), Feld staff.notice.",
      "pick": "document",
      "docField": "staff.notice"
    },
    {
      "key": "deduct_ok",
      "type": "boolean",
      "required": false,
      "description": "Der Admin bestätigt für die Schlussabrechnung: «Der Vertrag enthält die Klausel, der Betrag lässt das Existenzminimum» (OR 323b Abs. 2) – erst dann werden zu viel bezogene Ferien und Minusstunden abgezogen; nur bei employee oder fristlos durch company, z. B. false."
    }
  ],
  "other_employment": [
    {
      "key": "pensum",
      "type": "integer",
      "required": true,
      "description": "Pensum bei anderen Arbeitgebern zusammen in % – 0, wenn keine weitere Stelle, z. B. 20.",
      "min": 0,
      "max": 100
    },
    {
      "key": "replacement_pensum",
      "type": "integer",
      "required": true,
      "description": "Anteil eines Ersatzeinkommens (z. B. IV-Rente, Taggeld einer anderen Versicherung) in Prozent eines Vollpensums – 0, wenn keines, z. B. 0.",
      "min": 0,
      "max": 100
    }
  ],
  "permit": [
    {
      "key": "kind",
      "type": "string",
      "required": true,
      "description": "Art des Ausländerausweises, wie auf der Karte: B (Aufenthalt), C (Niederlassung), Ci (Familie von Diplomaten), L (Kurzaufenthalt), G (Grenzgänger), F (vorläufig aufgenommen), N (Asylsuchende) oder S (Schutzstatus), z. B. B.",
      "enum": [
        "B",
        "C",
        "Ci",
        "L",
        "G",
        "F",
        "N",
        "S"
      ]
    },
    {
      "key": "valid_until",
      "type": "date",
      "required": false,
      "description": "Gültig bis laut Ausweis (Pflicht ausser bei C, dort die Kontrollfrist), z. B. 2029-06-30."
    },
    {
      "key": "document_id",
      "type": "integer",
      "required": false,
      "description": "Objektnummer des Dokuments: Foto oder Scan beider Seiten des Ausweises (Feld staff.permit).",
      "pick": "document",
      "docField": "staff.permit"
    }
  ],
  "qst_tariff": [
    {
      "key": "code",
      "type": "string",
      "required": true,
      "description": "Tarifcode laut Verfügung oder eigener Einstufung: Buchstabe (A, B, C, H), Anzahl Kinder, Kirche (Y/N), z. B. A0N."
    },
    {
      "key": "canton",
      "type": "string",
      "required": true,
      "description": "Kanton, mit dem abgerechnet wird, z. B. TG.",
      "pick": "canton"
    }
  ],
  "sex": [
    {
      "key": "sex",
      "type": "string",
      "required": true,
      "description": "Geschlecht wie im AHV-Register – es bestimmt das Referenzalter (Frauen Jahrgang 1961–1963: 64 Jahre plus 3, 6 oder 9 Monate), z. B. female.",
      "enum": [
        "female",
        "male"
      ]
    }
  ],
  "spouse": [
    {
      "key": "swiss_or_c",
      "type": "boolean",
      "required": true,
      "description": "Hat der Ehegatte den Schweizer Pass oder die Niederlassung C? Dann entfällt die Quellensteuer, z. B. false."
    },
    {
      "key": "employed",
      "type": "boolean",
      "required": true,
      "description": "Ist der Ehegatte erwerbstätig (auch Teilzeit, auch im Ausland)? Das unterscheidet Tarif B und C, z. B. true."
    },
    {
      "key": "work_country",
      "type": "string",
      "required": false,
      "description": "Land der Arbeit des Ehegatten (Pflicht, wenn erwerbstätig), z. B. CH.",
      "pick": "country"
    },
    {
      "key": "work_canton",
      "type": "string",
      "required": false,
      "description": "Kanton der Arbeit (Pflicht, wenn in der Schweiz), z. B. SG.",
      "pick": "canton"
    }
  ]
} as const satisfies Record<string, readonly SchemaField[]>;
