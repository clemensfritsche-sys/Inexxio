/**
 * ►►► **Die Bank am Handy: Namen ganz, der Hinweis auf «Ausgaben» einmal** ◄◄◄ (`company-bank`, `company-bank-line`).
 *
 * Bug-Formen: der Hinweis stand an jeder Zeile, auch an der Kontogebühr und neben einem Vorschlag · der Name des Kontos war auf
 * «Bank C» gekürzt, weil Stand und «zu klären» in derselben Zeile Platz nahmen.
 *
 *     node --test scripts/bank-lines.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const React = (await import('react')).default;
const { renderToStaticMarkup } = (await import('react-dom/server')).default;
const html = async (name, props, answers = {}) => {
  globalThis.__answers = answers;
  const part = await load(`components/erp/${name === 'BankAccounts' ? 'company-bank' : 'company-bank-line'}.tsx`, {
    '@tanstack/react-query': `export const useQueryClient = () => ({ setQueryData() {} });
      export const useQuery = (q) => ({ data: globalThis.__answers[q.queryKey[0]] });`,
    '@/lib/api': 'export class ApiError extends Error {} export const api = {};',
    '@/lib/queries': "export const qk = { companyBank: () => ['bank'], bankLines: () => ['lines'], bankChoices: () => ['choices'] };",
    '@/components/erp/object-select': 'export const ObjectSelect = () => null;',
    '@/components/erp/obj-id': 'export const ObjId = () => null;',
    './company-takeover': 'export const TakeoverPart = () => null;',
  });
  return renderToStaticMarkup(React.createElement(part[name], props));
};
const LINE = { id: 1, day: '2027-01-25', value_day: '2027-01-25', amount: '-86.50', reversal: false, party: 'Bodensee Telecom AG', text: '99120',
  reference: null, journal_no: null, open: true, suggestion: null, explained: null, document: 1 };
const hint = (...lines) => html('BillHint', { lines: lines.map((l) => ({ ...LINE, ...l })) });

test('der Weg über «Ausgaben» steht einmal über den Zeilen, nie an einer', async () => {
  assert.equal((await hint({}, { id: 2 }, { id: 3 })).split('Eine Rechnung oder Quittung?').length, 2);
  assert.doesNotMatch(await html('BankRow', { line: LINE, currency: 'CHF', company: 1 }), /Quittung/);
});

test('er steht nur, wenn er hilft', async () => {
  const suggestion = { word: 'invoice', label: 'Rechnung bezahlt', about: 'RE-1', note: null, other_name: false, events: [], pays: [], line: null };
  for (const l of [{ party: null, text: 'Kontoführungsgebühr' }, { suggestion }, { open: false }, { amount: '86.50' }, { reversal: true }]) {
    assert.equal(await hint(l), '', JSON.stringify(l));
  }
});

test('der Name des Kontos hat die Zeile mit dem Betrag für sich und bricht um', async () => {
  const account = { id: 1, name: 'Bank CHF Betriebskonto', iban: 'CH2300700110012345678', currency: 'CHF', until: '2027-01-31', balance: '18401.00',
    months: [{ month: '2027-01', open: 6 }], gaps: [], closed_on: null, kept: false };
  const out = await html('BankAccounts', { company: 1 }, { bank: { accounts: [account], pockets: [], unseen: [], takeover: null } });
  const [, row] = out.match(/<button[^>]*aria-expanded[^>]*>(.*?)<\/button>/s);
  assert.match(row, /white-space:normal[^>]*>.*Bank CHF Betriebskonto/s);
  assert.doesNotMatch(row, /Stand|zu klären/);
  assert.match(out, /Stand 31\.0?1\.2027.*6 zu klären/s);
});
