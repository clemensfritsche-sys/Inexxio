"""**Das Vokabular für das Frontend — generiert, nicht gespiegelt.**

Schlüssel und Wörter, die das Backend festlegt und die Oberfläche schon braucht, bevor eine
Antwort da ist (die Symbole, die Wahl in einer Maske). Die eine Quelle wird ausgeschrieben – wie
``status-catalog.ts`` (``scripts/dump_statuses``) und ``api.ts`` (OpenAPI).

Was die Oberfläche selbst hält (Symbol, Farbwert, Hover-Satz), tippt sie **gegen die
generierten Schlüssel** (``Record<ChannelKind, LucideIcon>``): ein neuer Schlüssel im Backend
ist dann ein Typfehler im Frontend, ein entfernter auch. Die CI prüft, dass die Datei aktuell
ist (derselbe Vergleich wie bei den Typen).

    cd backend && python -m scripts.dump_vocab
"""

import json
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.domain import communication, competences, countries, payroll, payroll_federal, policy  # noqa: E402
from app.domain import conformity, template  # noqa: E402
from app.domain import article, assets, audio, checks, finish, loop, piece, recall, steps  # noqa: E402
from app.domain import staff_facts, timekeeping, year  # noqa: E402
from app.domain import cost_kinds, hs, incoterms, logins, money, vat_place  # noqa: E402

from app.services.attachments import MAX_FILE_BYTES  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "vocab.ts"

HEAD = """// ⚠ GENERIERT aus backend/app/domain/… – NICHT EDITIEREN.
//   Neu erzeugen: cd backend && python -m scripts.dump_vocab
//
// **Das Vokabular ist eine Quelle, kein Spiegel.** Ein neuer Schlüssel wird ausschliesslich
// im Backend ergänzt. Was die Oberfläche selbst hält (Symbol, Farbwert, Hover-Satz), tippt
// sie gegen die Typen hier (`Record<ChannelKind, …>`) – fehlt ein Eintrag, baut sie nicht.
"""


def _ts(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _list(name: str, doc: str, values: list[Any], type_name: str) -> list[str]:
    return [f"/** {doc} */", f"export const {name} = {_ts(values)} as const;",
            f"export type {type_name} = (typeof {name})[number];", ""]


def _map(name: str, doc: str, values: dict[str, Any], key_type: str = "") -> list[str]:
    lines = [f"/** {doc} */", f"export const {name} = {{"]
    lines += [f"  {_ts(k)}: {_ts(v)}," for k, v in values.items()]
    lines.append("} as const;")
    if key_type:
        lines.append(f"export type {key_type} = keyof typeof {name};")
    return lines + [""]


def _staff_facts() -> list[str]:
    """Die Personalangaben (`domain/staff_facts.CATALOG`): je Art Wort, wer sie einträgt, ob
    mehrere; je Feld der Titel; je Auswahl Wert → Wort. Die Felder selbst (Typ, Pflicht,
    Beschreibung) liest die Oberfläche aus `openapi.json` (`lib/pay-schema`)."""
    cat = staff_facts.CATALOG
    lines = _map("STAFF_FACT_KINDS", "Die Arten der Personalangaben, in dieser Reihenfolge "
                 "(`staff_facts.CATALOG`) – `by`: die Person meldet oder nur der Admin.",
                 {k: {"label": c.label, "by": c.by, "keyed": c.keyed} for k, c in cat.items()},
                 "StaffFactKind")
    lines += _map("STAFF_FACT_TITLES", "Je Art der Titel jedes Feldes (`Field(title=…)`).",
                  {k: {f: fi.title for f, fi in c.model.model_fields.items()} for k, c in cat.items()})
    lines += _map("STAFF_FACT_CHOICES", "Je Art die Wörter der Auswahlfelder: Feld → Wert → Wort "
                  "(`Kind.words`).", {k: c.words for k, c in cat.items() if c.words})
    words = list(dict.fromkeys(w for c in cat.values() if c.by == staff_facts.PERSON
                               for w in [c.label, *(fi.title for fi in c.model.model_fields.values()),
                                         *(x for t in c.words.values() for x in t.values())]))
    lines += _list("STAFF_FACT_WORDS", "Was die Person davon im Konto liest – jedes Wort ist in "
                   "jeder Sprache übersetzt (`src/i18n`, Wächter `scripts/i18n.test.mjs`).",
                   words, "StaffFactWord")
    lines += _list("STAFF_FACT_REQUIRED", "Pflicht für jede Anstellung mit Lohn "
                   "(`staff_facts.REQUIRED`).", list(staff_facts.REQUIRED), "RequiredStaffFact")
    lines += _map("PAY_LINE_ARTS", "Die Lohnarten einer Zeile von Hand und ihr Wort "
                  "(`payroll.BY_HAND` · `WAGE_KINDS`).",
                  {k: payroll.WAGE_KINDS[k].word for k in payroll.BY_HAND}, "PayLineArt")
    lines += _list("MARRIED", "Zivilstände einer Ehe (`payroll.MARRIED`) – nur dann gibt es den "
                   "Ehegatten.", list(payroll.MARRIED), "MarriedStatus")
    lines.append("/** Die Lohnwerte des Bundes je Jahr – fest im Code, nur gezeigt: [Schlüssel, Wort, "
                 "Wert] (`domain/payroll_federal`). */")
    lines.append("export const FEDERAL_RATES: Readonly<Record<string, readonly (readonly [string, "
                 "string, string])[]>> = " + json.dumps(payroll_federal.table(), ensure_ascii=False)
                 + " as const;\n")
    return lines


def build() -> str:
    lines = [HEAD]
    lines += _list("COMPETENCES", "Die Fähigkeiten – eine Liste (`domain/competences`).",
                   list(competences.COMPETENCES), "Competence")
    lines += _map("CONFORMITY_WORDS", "Die Mappe zur Konformität (`domain/conformity`): was es ist, die Fragen zum Umbau, weitere "
                  "Vorschriften.", {"kind": conformity.KINDS, "change": conformity.CHANGE,
                                    "acts": {k: a[0] for k, a in conformity.ACTS.items()}})
    lines += ["/** Was wir nicht allein erklären (`domain/conformity.EXCLUDED`). */",
              f"export const CONFORMITY_EXCLUDED = {_ts(conformity.EXCLUDED)};", ""]
    lines += _map("TEMPLATE_WORDS", "Die Wahlen im Inhalt einer Vorlage: Teil → Wert → Wort "
                  "(`domain/template.WORDS`).", template.WORDS)
    lines += _map("ARTICLE_WORDS", "Die Wahlen und Wörter des Artikels (E8, `domain/article`): Teil → Wert → Wort.",
                  {"trace": article.TRACE, "maturity": article.MATURITY, "interchange": article.INTERCHANGE,
                   "previous": article.PREVIOUS, "state": article.STATES, "role": article.ROLES,
                   "body": {u: money.UNITS[u].word for u in sorted(article.BODY_UNITS)},
                   "fields": article.FIELDS})
    lines += _map("PIECE_WORDS", "Die Wörter des Stücks (E9, `domain/piece`): Teil → Wert → Wort.",
                  {"origin": piece.ORIGINS, "origin_all": piece.ORIGIN_WORDS, "state": piece.STATES, "mark": piece.MARKS, "recall": recall.HOW})
    lines += _map("LOOP_WORDS", "Die Wörter der Wiederholung (E15, `domain/loop`): Teil → Wert → Wort.",
                  {"every": loop.EVERY_WORDS})
    lines += _map("FINISH_WORDS", "Die Wörter des Schlusses (E13, `domain/finish`): Teil → Wert → Wort.",
                  {"target": finish.TARGETS})
    lines += _map("STEP_WORDS", "Die Wörter der Schritte (E10a, `domain/steps`): Teil → Wert → Wort.",
                  {"state": steps.STATES, "kind": steps.KINDS})
    lines += _map("CHECK_WORDS", "Die Wörter der Prüfpunkte (E11, `domain/checks`, `domain/template`): Teil → Wert → Wort.",
                  {"form": checks.FORMS, "by": checks.BY, "if_bad": checks.IF_BAD,
                   "version": template.VERSION_STATES,
                   "deviation": steps.DEVIATIONS})
    lines += _map("DELIVERY_LABELS", "Versandarten einer E-Mail (`communication.DELIVERIES`).",
                  communication.DELIVERIES, "DeliveryKey")
    lines.append("/** Das Wort der Anrede einer Mail (`communication.GREETING`). */")
    lines.append(f"export const GREETING = {_ts(communication.GREETING)};\n")
    lines.append("/** «Re:», «AW:», «Fwd:» … vor einem Betreff – ein Muster, gelesen mit `i` "
                 "(`communication.REPLY_PREFIX`). */")
    lines.append(f"export const REPLY_PREFIX = {_ts(communication.REPLY_PREFIX)};\n")
    kinds = list(dict.fromkeys([*(c.kind for c in communication.CHANNELS.values()),
                                communication.channel(communication.company(1)).kind]))
    lines += _list("CHANNEL_KINDS", "Arten eines Kanals (`communication.CHANNELS` + Postfach).",
                   kinds, "ChannelKind")
    icons = list(dict.fromkeys([*(a.icon for a in timekeeping.ARTS),
                                *(h[2] for h in timekeeping.HINTS.values())]))
    lines += _list("TIME_ICON_NAMES", "Lucide-Namen der Zeiterfassung (`timekeeping.ARTS`, "
                   "`HINTS`).", icons, "TimeIconName")
    tax = lambda t: {"uid": {"label": t.uid.label, "example": t.uid.example},  # noqa: E731
                     "vat": t.vat and {"label": t.vat.label, "example": t.vat.example}}
    lines += _list("COMPANY_COUNTRIES", "Das Land einer Firma – die Wahl, gespeichert als "
                   "Klarname (`countries.COMPANY_COUNTRIES`).",
                   [{"iso2": c.iso2, "name": c.name} for c in countries.COMPANY_COUNTRIES],
                   "CompanyCountry")
    lines += _list("ADDRESS_COUNTRIES", "Das Land einer Anschrift im Adressbuch, als ISO-2 "
                   "(`countries.ADDRESS_COUNTRIES`).", list(countries.ADDRESS_COUNTRIES),
                   "AddressCountry")
    lines += _map("COUNTRY_ALIASES", "Ländername (klein) → ISO-2 – was der Dienst kennt "
                  "(`countries.ALIASES`, `services/address.iso2`).", countries.ALIASES)
    lines += _map("COUNTRY_CURRENCY", "ISO-2 → Funktionswährung, der Vorschlag beim Land "
                  "(`countries.CURRENCY`, `sites.currency_for_country`).", countries.CURRENCY)
    lines += _map("TAX_IDS", "Steuerliche Kennungen je Land – `vat: null`: keine MWST "
                  "(`countries.TAX_IDS`).", {k: tax(t) for k, t in countries.TAX_IDS.items()})
    lines.append("/** Ohne Eintrag in `TAX_IDS` (`countries.TAX_IDS_DEFAULT`). */")
    lines.append(f"export const TAX_IDS_DEFAULT = {_ts(tax(countries.TAX_IDS_DEFAULT))} as const;\n")
    lines += _list("COUNTRIES", "Jedes Land, das das ERP kennt, als ISO-2 (`countries.ISO2`) – den "
                   "Namen sagt der Browser (`Intl.DisplayNames`) in der Sprache der Seite.",
                   sorted(countries.ISO2), "CountryCode")
    lines += _list("CANTONS", "Die Kantone (`timekeeping.CANTONS`): Kürzel und Name.",
                   [{"code": c, "name": n} for c, n in timekeeping.CANTONS], "Canton")
    lines += _staff_facts()
    lines += _map("MONEY_LINE_KINDS", "Arten einer Position am Beleg (`money.LINE_KINDS`).",
                  money.LINE_KINDS, "MoneyLineKind")
    lines += _map("WORK_PLACES", "Der Ort der Arbeit an einem Gegenstand (`vat_place.WORK_PLACES`).",
                  vat_place.WORK_PLACES, "WorkPlace")
    lines += _map("WORK_WHERE", f"«{vat_place.WHERE_QUESTION}» – die Frage an eine Arbeit mit Bezug zum Ausland "
                  "(`vat_place.WHERE`): Ort der Arbeit bzw. `service` → Wort und Hilfe.",
                  {k: {"label": w, "hint": h} for k, (w, h) in vat_place.WHERE.items()}, "WorkWhere")
    lines += _map("ASSEMBLY", "«Montieren wir dort?» – ohne Vorgabe (`vat_place.ASSEMBLY`; welche gelten: `assembly_choices`).",
                  vat_place.ASSEMBLY, "Assembly")
    lines += _map("INCOTERMS", "Die Lieferbedingungen (Incoterms 2020, `incoterms.INCOTERMS`): Kürzel → Name und Satz.",
                  {i.key: {"label": i.label, "hint": i.hint} for i in incoterms.INCOTERMS}, "Incoterm")
    lines += _map("MONEY_UNITS", "Die Einheiten einer Position, in dieser Reihenfolge – Zeichen → Wort "
                  "und UN/ECE-Code (`money.UNITS`); die erste ist der Vorschlag.",
                  {u.sign: {"word": u.word, "code": u.code} for u in money.UNITS.values()}, "MoneyUnit")
    lines += _map("ZERO_REASONS", "Gründe für Preis 0 (R68, `money.ZERO_REASONS`).",
                  money.ZERO_REASONS, "ZeroReason")
    lines += _map("INVOICE_KINDS", "Rechnungsarten (`money.INVOICE_KINDS`; E4: Schluss-, Anzahlungs- und Teilrechnung).",
                  money.INVOICE_KINDS, "InvoiceKind")
    lines += _map("TAX_CODES", "Die Steuercodes – Wort und Pflichtsatz auf dem Papier "
                  "(`money.CODES`; der Satz am Tag sagt der Dienst).",
                  {c.key: {"word": c.word, "note": c.note} for c in money.CODES.values()},
                  "TaxCode")
    lines += _map("PAYMENT_METHODS", "Der Weg einer Zahlung (`money.METHODS`; `online` bucht nur "
                  "der Zahlungsdienst).", money.METHODS, "PaymentMethod")
    lines += _map("MONEY_STATES", "Der Zustand eines Belegs (`money.STATES`).", money.STATES,
                  "MoneyState")
    lines += _map("MONEY_EVENT_WORDS", "Die Wörter der Geldereignisse (`money.EVENT_WORDS`).",
                  money.EVENT_WORDS, "MoneyEventKind")
    lines += _map("MONEY_STAGES", "Die Stufen eines Belegs (E4, `money.STAGES`, abgeleitet).",
                  money.STAGES, "MoneyStage")
    lines += _map("RATE_SOURCES", "Woher der Kurs eines Geldereignisses in Fremdwährung kommt (E5b-1, "
                  "`money.RATE_SOURCES`) – Quelle → Hover.", money.RATE_SOURCES, "RateSource")
    lines += _map("SALE_CURRENCIES", "In diesen Währungen verkauft das ERP (E5b-1, `money.SALE_CURRENCIES`).",
                  {c: c for c in money.SALE_CURRENCIES}, "SaleCurrency")
    lines += _map("ORIGIN_FIRST", "Die Ursprungsländer, die eine Ware mit Ausfuhr zuerst anbietet (E5b-2, "
                  "`money.ORIGIN_FIRST`) – jedes andere über «andere …»; ohne Vorbelegung.",
                  {c: c for c in money.ORIGIN_FIRST}, "OriginFirst")
    lines.append("/** Was die Zolltarifnummer verlangt (E5b-2, `hs.RULE`) – der Satz im Hover des Feldes. */")
    lines.append(f"export const HS_RULE = {_ts(hs.RULE)};\n")
    lines += _map("CREDIT_MODES", "Die drei Formen einer Gutschrift (E5a, `money.CREDIT_MODES`).",
                  money.CREDIT_MODES, "CreditMode")
    lines += _map("FEE_KINDS", "Der Rechtsgrund der Stornogebühr (E5 Runde 2, `money.FEE_KINDS`): Vergütung mit "
                  "dem Code der Leistung · Annullierungsentschädigung ohne MWST.", money.FEE_KINDS, "FeeKind")
    lines += _map("INVOICE_STATES", "Der Stand einer Rechnung (E5a, `money.INVOICE_STATES`, "
                  "`money.invoice_state`).", money.INVOICE_STATES, "InvoiceState")
    lines += _map("OWNERSHIP", "Die Eigentumswahl am Beleg (R15, `money.OWNERSHIP`).",
                  money.OWNERSHIP, "Ownership")
    lines += _map("ACCEPT_WAYS", "Wie eine Zusage kam (`money.ACCEPT_WAYS`; `link` nur über /dokument).",
                  money.ACCEPT_WAYS, "AcceptWay")
    lines += _map("REJECT_REASONS", "Warum eine Offerte abgelehnt wurde (`money.REJECT_REASONS`, freiwillig).",
                  money.REJECT_REASONS, "RejectReason")
    lines += _map("OFFER_STATES", "Ob sich eine Offerte annehmen lässt (`money.OFFER_STATES`).",
                  money.OFFER_STATES, "OfferState")
    lines += _list("WRITEOFF_REASONS", "Vorschläge für den Grund einer Ausbuchung "
                   "(`money.WRITEOFF_REASONS`, frei änderbar).", list(money.WRITEOFF_REASONS),
                   "WriteoffReason")
    lines += _map("COST_KINDS", "Die Kostenarten an der Gesellschaft (E6-1, `cost_kinds.KINDS`, vorläufig) – "
                  "Schlüssel → Wort, Hover, ob stillgelegt und ob MWST darauf stehen kann.",
                  {k: {"word": c.word, "hint": c.hint, "retired": c.retired, "vat": c.vat} for k, c in cost_kinds.KINDS.items()},
                  "CostKind")
    lines += _map("PURCHASE_CODES", "Die Steuersätze auf einer Lieferantenrechnung (E6-1, `money.PURCHASE_CODES`).",
                  money.PURCHASE_CODES, "PurchaseCode")
    lines += _map("PURCHASE_RATES", "Die Sätze der Inlandcodes je Stichtag (`money.RATES`) – nur zur Anzeige "
                  "«Normalsatz 8.1 %» am Tag der Lieferantenrechnung; gerechnet wird am Server.",
                  {d.isoformat(): {c: f"{r[c].normalize():f}" for c in money.PURCHASE_CODES if c in r}
                   for d, r in sorted(money.RATES.items())})
    lines += _map("BILL_KINDS", "Die Art einer Position einer Lieferantenrechnung (E6-1, `money.BILL_KINDS`).",
                  money.BILL_KINDS, "BillKind")
    lines += _map("EXPENSE_STATES", "Der Stand einer Lieferantenrechnung bzw. eines Lieferanten (E6-1, "
                  "`money.EXPENSE_STATES`).", money.EXPENSE_STATES, "ExpenseState")
    lines += _map("YEAR_QUESTIONS", "Die Fragen zum Anhang der Jahresrechnung (Buchhaltung 4, `year.QUESTIONS`, OR 959c).",
                  {k: {"ask": q.ask, "word": q.word} for k, q in year.QUESTIONS.items()}, "YearQuestion")
    lines += _map("YEAR_STAFF", "Vollzeitstellen im Jahresdurchschnitt (`year.STAFF`).", year.STAFF, "YearStaff")
    lines += _map("YEAR_ROWS", "Die Zeilen über Neujahr (`year.ROWS`): Wort und Beispiele.",
                  {k: {"word": r.word, "text": r.text} for k, r in year.ROWS.items()}, "YearRow")
    lines += _map("ASSET_CLASSES", "Die Klassen der Anlagen (E14, `assets.CLASSES`): Wort und höchster Satz in Prozent "
                  "vom Anschaffungswert im Jahr (die Hälfte des Merkblatts A der ESTV).",
                  {k: {"word": c.word, "rate": f"{c.rate.normalize():f}"} for k, c in assets.CLASSES.items()},
                  "AssetClass")
    lines += _map("LOGIN_WORDS", "Konten bei Anbietern (U117, `domain/logins`): Anmeldung über, zweite Bestätigung.",
                  {"via": logins.VIA, "second": logins.SECOND})
    lines += _map("LOGIN_RULES", "Wo Telefonnummer und zweite Bestätigung entfallen, und was am Handy hängt (`domain/logins`).",
                  {"elsewhere": logins.ELSEWHERE, "without_second": logins.WITHOUT_SECOND, "on_phone": logins.ON_PHONE})
    lines += ["/** Ab diesem Nettowert (CHF) ist ein Betriebsmittel eine Anlage (`assets.LIMIT`). */",
              f"export const ASSET_LIMIT = {int(assets.LIMIT)};", ""]
    lines += _list("AUDIO_ENDINGS", "Eine Tondatei, die sich abschreiben lässt (`audio.ENDINGS`).", list(audio.ENDINGS), "AudioEnding")
    lines += ["/** So gross darf eine Tondatei sein, in MB (`audio.MAX_MB`). */",
              f"export const AUDIO_MAX_MB = {audio.MAX_MB};", "",
              "/** So gross darf eine Datei sein, in MB (`attachments.MAX_FILE_BYTES`). */",
              f"export const FILE_MAX_MB = {MAX_FILE_BYTES // 1024 // 1024};", ""]
    lines += _list("ROLES", "Die Rollen – die Rolle ist der Zugang (`policy.ROLES`).",
                   list(policy.ROLES), "Role")
    lines += _list("STAFF_ROLES", "Wer ins ERP darf (`policy.STAFF_ROLES`) – gefragt nur über "
                   "`record-status.isStaff`.", list(policy.STAFF_ROLES), "StaffRole")
    lines += [
        "/** Ein Eintrag einer Tabelle zu einem Schlüssel, der von aussen kommt (Antwort, Entwurf)",
        " *  – `undefined`, wenn es ihn nicht gibt (auch nicht über den Prototyp). */",
        "export function lookup<K extends string, V>(table: Readonly<Record<K, V>>,",
        "                                            key: string | null | undefined): V | undefined {",
        "  return key != null && Object.prototype.hasOwnProperty.call(table, key)",
        "    ? table[key as K] : undefined;",
        "}",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    OUT.write_text(build(), encoding="utf-8")
    print(f"Vokabular → {OUT}")


if __name__ == "__main__":
    main()
