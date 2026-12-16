"""**Das Vokabular für das Frontend — generiert, nicht gespiegelt.**

Schlüssel und Wörter, die das Backend festlegt und die Oberfläche schon braucht, bevor eine
Antwort da ist (der Editor, die Symbole, die Wahl im Entwurf). Vorher standen sie von Hand in
``lib/modules.ts`` & Co., und ein Test verglich beide Seiten per Textsuche
(``tests/test_frontend_mirrors.py``). Jetzt wird die eine Quelle ausgeschrieben – wie
``status-catalog.ts`` (``scripts/dump_statuses``) und ``api.ts`` (OpenAPI).

Was die Oberfläche selbst hält (Symbol, Farbwert, Hover-Satz), tippt sie **gegen die
generierten Schlüssel** (``Record<ModuleKey, LucideIcon>``): ein neuer Schlüssel im Backend
ist dann ein Typfehler im Frontend, ein entfernter auch. Die CI prüft, dass die Datei aktuell
ist (derselbe Vergleich wie bei den Typen).

    cd backend && python -m scripts.dump_vocab
"""

import json
import pathlib
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from app.domain import capture_types, communication, competences, content, countries, incoterms, loop  # noqa: E402
from app.domain import modules, order_date, payroll, payroll_federal, policy, staff_facts, step, timekeeping, voucher  # noqa: E402
from app.models.instance import KINDS  # noqa: E402
from app.schemas.order import DRAFT_OBJECT_ID  # noqa: E402
from app.schemas.process import CapturePoint, PointModel  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "vocab.ts"

HEAD = """// ⚠ GENERIERT aus backend/app/domain/… – NICHT EDITIEREN.
//   Neu erzeugen: cd backend && python -m scripts.dump_vocab
//
// **Das Vokabular ist eine Quelle, kein Spiegel.** Ein neuer Schlüssel wird ausschliesslich
// im Backend ergänzt. Was die Oberfläche selbst hält (Symbol, Farbwert, Hover-Satz), tippt
// sie gegen die Typen hier (`Record<ModuleKey, …>`) – fehlt ein Eintrag, baut sie nicht.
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


_TS_TYPES = {"string": "string", "number": "number", "integer": "number", "boolean": "boolean"}


def _interface(model: Any) -> list[str]:
    """Ein Pydantic-Modell als TypeScript-Schnittstelle – nur die einfachen Formen, die es
    hier gibt (Text, Zahl, Ja/Nein, jeweils optional ``null``); alles andere bricht ab."""
    schema = model.model_json_schema()
    required = set(schema.get("required", ()))
    lines = [f"/** `{model.__module__}.{model.__name__}` */",
             f"export interface {model.__name__} {{"]
    for field, spec in schema["properties"].items():
        kinds = [s["$ref"].rsplit("/", 1)[-1] if "$ref" in s else s["type"]
                 for s in spec.get("anyOf", [spec])]
        # Ein eingebettetes Modell heisst wie seine eigene Schnittstelle (vorher erzeugt).
        ts = " | ".join(_TS_TYPES.get(k, k) if k != "null" else "null" for k in kinds)
        lines.append(f"  {field}{'' if field in required else '?'}: {ts};")
    return lines + ["}", ""]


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
    beleg = modules.MODULES[modules.BELEG]
    lines = [HEAD]
    lines += _list("INSTANCE_KINDS", "Instanz-Arten (`models/instance.KINDS`).",
                   list(KINDS), "InstanceKind")
    lines += _list("MODULE_KEYS", "Die Prozessschrittmodule (`domain/modules.KEYS`).",
                   list(modules.KEYS), "ModuleKey")
    lines += _map("MODULE_TONES", "Die Farbfamilie je Modul (`Module.tone`).", modules.TONES)
    lines.append("export type ModuleTone = (typeof MODULE_TONES)[ModuleKey];\n")
    lines += _list("COMPETENCES", "Die Kompetenzen – eine Liste (`domain/competences`).",
                   list(competences.COMPETENCES), "Competence")
    lines += _map("MODULE_COMPETENCES", "Die Vorgabe je Modul (`Module.competence`), am Schritt "
                  "tauschbar, wo `MODULE_COMPETENCE_CHOOSABLE` es sagt.",
                  {k: m.competence for k, m in modules.MODULES.items()})
    lines += _list("MODULE_COMPETENCE_CHOOSABLE", "Module, an deren Schritt die Kompetenz "
                   "wählbar ist (`Module.choosable`); sonst steht sie fest.",
                   [k for k, m in modules.MODULES.items() if m.choosable], "ChoosableModule")
    lines += _list("MODULE_GUIDES", "Module mit Anleitung am Schritt (`Module.guides`).",
                   [k for k, m in modules.MODULES.items() if m.guides], "GuidedModule")
    lines += _list("MODULE_EQUIPS", "Module mit Unterlagen und Hilfsmitteln am Schritt "
                   "(`Module.equips`).",
                   [k for k, m in modules.MODULES.items() if m.equips], "EquippedModule")
    lines.append("/** Grenzen der Anleitung und der Listen am Schritt (`domain/modules`). */")
    lines.append(f"export const STEP_LIMITS = {{ guide: {modules.GUIDE_MAX}, point: "
                 f"{modules.POINT_MAX}, refs: {modules.REFS_MAX} }} as const;\n")
    lines.append("/** Allgemeintoleranz ISO 2768-m: [bis mm, ± mm] (`domain/step.ISO_2768_M`). */")
    lines.append("export const ISO_2768_M: readonly (readonly [number, number])[] = "
                 + json.dumps([[u, t] for u, t in step.ISO_2768_M]) + " as const;\n")
    lines += _list("CAPTURE_KEYS", "Erfassungspunkt-Typen (`domain/capture_types.KEYS`).",
                   list(capture_types.KEYS), "CaptureKey")
    lines += _map("DISPOSAL_ACTIONS", "Aussondern: Ausprägung → Verb (`Aussondern.ACTIONS`).",
                  modules.Aussondern.ACTIONS, "DisposalMode")
    lines += _map("VOUCHER_DIRECTIONS", "Die Richtungen eines Geldvorgangs (`voucher.DIRECTIONS`)"
                  " – `weQuote`: wir nennen den Preis (`quoted_by`).", {
                      k: {"label": d.label, "hint": d.hint, "partyRef": d.party_ref,
                          "weQuote": d.quoted_by == voucher.BY_US}
                      for k, d in voucher.DIRECTIONS.items()}, "VoucherDirectionKey")
    lines.append("/** Die Gegenpartei – in beiden Richtungen gleich (`voucher.PARTY`). */")
    lines.append(f"export const VOUCHER_PARTY = {_ts(voucher.PARTY)};\n")
    lines += _map("CONTENT_SHOWN", "Wie eine Menge mit Inhalt gezeigt wird (`content.SHOWN`): "
                  "Einheit → [grössere Einheit, Faktor] – 23'000 mm → 23 m.",
                  {k: list(v) for k, v in content.SHOWN.items()})
    lines.append("/** So fein darf eine Menge sein (`content.DECIMALS`). */")
    lines.append(f"export const CONTENT_DECIMALS = {content.DECIMALS};\n")
    lines.append("/** Das eine Wort für die Leistung – am Modul und am Beleg (`voucher.TASK`). */")
    lines.append(f"export const VOUCHER_TASK = {_ts(voucher.TASK)};\n")
    lines.append("/** «Dieser Artikel» als vorgegebener Preis in der Vorlage (`Beleg.THIS`). */")
    lines.append(f"export const PRICE_THIS_ARTICLE = {_ts(modules.Beleg.THIS)};\n")
    stages = [*voucher.STAGES, voucher.DONE, voucher.CANCELLED]
    lines += _map("VOUCHER_STAGE", "Stufen und Ausgänge eines Geldvorgangs (`voucher.STAGES`, "
                  "`DONE`, `CANCELLED`) – Schlüssel, keine Wörter.", {s: s for s in stages},
                  "VoucherStageKey")
    lines += _map("VOUCHER_STATES", "Der Stand eines Belegs – Karte und Zahlungsliste "
                  "(`voucher.STATES`): Schlüssel → Wort.",
                  {k: word for k, (word, _tone) in voucher.STATES.items()}, "VoucherStateKey")
    lines += _map("QUOTE_STATE","Zustände einer Angebotszeile (`voucher.ASKED` …).", {
        "asked": voucher.ASKED, "quoted": voucher.QUOTED, "declined": voucher.DECLINED,
        "chosen": voucher.CHOSEN})
    lines += _map("VOUCHER_PRESET_LABELS", "Was das Modul dem Beleg vorgeben darf "
                  "(`Beleg.PRESETS` / `PRESET_LABELS`), in dieser Reihenfolge.",
                  {k: beleg.PRESET_LABELS[k] for k in beleg.PRESETS}, "VoucherPresetKey")
    lines += _list("VOUCHER_OWNERSHIP", "Wem die Stücke danach gehören (`voucher.OWNERSHIP`).",
                   [{"value": v, "label": w} for v, w in voucher.OWNERSHIP], "VoucherOwnership")
    lines += _list("INCOTERMS", "Die Klauseln der Incoterms 2020 (`incoterms.INCOTERMS`).",
                   [{"key": t.key, "label": t.label} for t in incoterms.INCOTERMS], "Incoterm")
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
    lines += _map("LOOP_EVERY", "Takte der Wiederholung (`loop.EVERY`).",
                  {k: word for k, (word, _months) in loop.EVERY.items()}, "LoopEvery")
    lines += _map("LOOP_TAKES", "Was eine Wiederholung je Zeile nimmt (`loop.TAKES`).",
                  loop.TAKES, "LoopTake")
    lines += _map("ORDER_DATE_KINDS", "Das eine Datum am Auftrag (`order_date.KINDS`): Wort im "
                  "Prozessbild.", {k: word for k, (word, _paper) in order_date.KINDS.items()},
                  "OrderDateKind")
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
    lines += _list("ROLES", "Die Rollen – die Rolle ist der Zugang (`policy.ROLES`).",
                   list(policy.ROLES), "Role")
    lines += _list("STAFF_ROLES", "Wer ins ERP darf (`policy.STAFF_ROLES`) – gefragt nur über "
                   "`record-status.isStaff`.", list(policy.STAFF_ROLES), "StaffRole")
    lines.append("/** Wie ein Entwurf im Prozessbild heisst (`schemas/order.DRAFT_OBJECT_ID`). */")
    lines.append(f"export const DRAFT_OBJECT_ID = {_ts(DRAFT_OBJECT_ID)};\n")
    lines += _interface(PointModel)
    lines += _interface(CapturePoint)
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
