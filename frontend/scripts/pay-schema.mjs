/**
 * ►►► **Die Felder des Lohns – generiert, nicht gespiegelt.** ◄◄◄
 *
 * Liest `backend/openapi.json` und schreibt `src/lib/pay-schema.ts`: je Feld der Sätze einer
 * Gesellschaft (`Rates`, je Kanton der Quellensteuer `QstCanton`), einer Zeile von Hand (`PayLineIn`), der Anstellung (`ContractIn`) und je Art einer Personalangabe (`StaffFactIn.value`, `x-value-by-kind`)
 * Schlüssel, Art, Pflicht, Auswahl, Grenzen und **die Beschreibung des Backends** – sie steht
 * als Hover-Info am Feld (das Feld erklärt sich, für Mensch und KI dasselbe).
 *
 * Läuft mit `npm run generate:types`; `--check` vergleicht nur (Wächter `pay-schema.test.mjs`).
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const OPENAPI = resolve(HERE, '../../backend/openapi.json');
export const TARGET = resolve(HERE, '../src/lib/pay-schema.ts');

/** Ein Feld aus seinem JSON-Schema: `anyOf` mit `null` heisst freiwillig. */
function field(key, spec, required) {
  const parts = spec.anyOf ?? [spec];
  const real = parts.filter((p) => p.type !== 'null');
  const first = real[0] ?? {};
  const type = first.format === 'date' ? 'date'
    : first.type === 'array' ? 'list'
    : first.type === 'number' ? 'number'
    : first.type ?? 'string';
  const out = { key, type, required: required.includes(key) && real.length === parts.length,
                description: spec.description ?? '' };
  if (spec['x-pick']) out.pick = spec['x-pick'];
  if (spec['x-field']) out.docField = spec['x-field'];
  const enumOf = spec.enum ?? first.enum;
  if (enumOf) out.enum = enumOf;
  for (const [from, to] of [['minimum', 'min'], ['maximum', 'max'], ['maxLength', 'maxLength'],
    ['pattern', 'pattern'], ['maxItems', 'maxItems']]) {
    if (first[from] != null) out[to] = first[from];
  }
  return out;
}

function fieldsOf(schema) {
  const required = schema.required ?? [];
  return Object.entries(schema.properties ?? {}).map(([k, v]) => field(k, v, required));
}

export function build(openapi) {
  const s = openapi.components.schemas;
  const rates = fieldsOf(s.Rates);
  const qst = fieldsOf(s.QstCanton);
  const line = fieldsOf(s.PayLineIn);
  const art = s.PayLineIn.properties.art;
  const words = Object.fromEntries(art.enum.map((k) => {
    const found = art.description.match(new RegExp(`'${k}' = ([^;]+?)(?:;|\\.$)`));
    if (!found) throw new Error(`Lohnart ${k} ohne Wort in PayLineIn.art`);
    return [k, found[1]];
  }));
  const contract = fieldsOf(s.ContractIn);
  const byKind = s.StaffFactIn.properties.value['x-value-by-kind'];
  const kinds = Object.fromEntries(Object.entries(byKind).map(([k, v]) => [k, fieldsOf(v)]));
  const json = (x) => JSON.stringify(x, null, 2);
  return `// GENERIERT von scripts/pay-schema.mjs aus backend/openapi.json – nicht von Hand ändern
// (\`npm run generate:types\`). Die Beschreibungen sind die des Backends (\`domain/payroll.Rates\`,
// \`domain/staff_facts\`).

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
  /** Woraus das Feld wählt (\`x-pick\`): ein Land, ein Kanton, ein Dokument im Pflichtfeld \`docField\`. */
  readonly pick?: 'country' | 'canton' | 'document';
  readonly docField?: string;
}

/** Die Sätze einer eigenen Gesellschaft – in der Reihenfolge des Backends. */
export const RATE_FIELDS = ${json(rates)} as const satisfies readonly SchemaField[];

/** Eine Zeile der Quellensteuer in den Sätzen (\`Rates.qst\`): ein Kanton, mit dem abgerechnet wird. */
export const QST_CANTON_FIELDS = ${json(qst)} as const satisfies readonly SchemaField[];

/** Eine Zeile von Hand (\`POST /erp/records/{nr}/pay/lines\`). */
export const PAY_LINE_FIELDS = ${json(line)} as const satisfies readonly SchemaField[];

/** Die Lohnarten einer Zeile von Hand und ihr Wort (aus der Beschreibung von \`PayLineIn.art\`). */
export const PAY_LINE_ARTS = ${json(words)} as const;

/** Die Anstellung (ein Vertrag der Zeiterfassung, mit Lohn) – \`POST /erp/time/{nr}/contracts\`. */
export const CONTRACT_FIELDS = ${json(contract)} as const satisfies readonly SchemaField[];

/** Je Art einer Personalangabe die Felder ihres Werts. */
export const STAFF_FACT_FIELDS = ${json(kinds)} as const satisfies Record<string, readonly SchemaField[]>;
`;
}

const isMain = process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  const out = build(JSON.parse(readFileSync(OPENAPI, 'utf8')));
  if (process.argv.includes('--check')) {
    if (readFileSync(TARGET, 'utf8') !== out) {
      console.error('src/lib/pay-schema.ts ist veraltet – npm run generate:types');
      process.exit(1);
    }
  } else {
    writeFileSync(TARGET, out);
  }
}
