/**
 * ►►► **Konten bei Anbietern** (U116, `components/erp/logins`) ◄◄◄ – am Anbieter nur seine, an der eigenen Gesellschaft alle.
 *
 * Bug-Formen: der Anbieter zeigte die Konten anderer Firmen · «Google» als Anmeldung stand als «noch offen» da, obwohl die
 * zweite Bestätigung am Google-Konto gilt · ein Konto nur mit Passwort fiel nicht auf.
 *
 *     node --test scripts/logins.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const React = (await import('react')).default;
const { renderToStaticMarkup } = (await import('react-dom/server')).default;
const L = (id, company, more) => ({ id, company_object_id: company, company: `Firma ${company}`, email: `k${id}@x.ch`, via: 'password', second: null, phone: null, ...more });
const ROWS = [L(1, 7, { second: 'sms', phone: '+41 79 000 00 00' }), L(2, 8, { via: 'google' }), L(3, 8, { second: 'none' }), L(4, 9, {}), L(5, 9, { email: null, via: 'passkey' })];
const html = async (name, props = {}) => {
  const part = await load('components/erp/logins.tsx', {
    '@tanstack/react-query': `export const useQuery = () => ({ isPending: false, data: ${JSON.stringify(ROWS)} });`,
    '@/lib/api': 'export class ApiError extends Error {} export const api = {};',
    '@/lib/queries': "export const qk = { logins: () => ['logins'] };",
    '@/components/erp/obj-id': 'export const useErpNav = () => null;',
    '@/components/erp/detail-frame': 'export const Card = ({ children }) => children;',
  });
  return renderToStaticMarkup(React.createElement(part[name], props));
};

test('am Anbieter stehen nur seine Konten', async () => {
  const out = await html('CompanyLogins', { company: 8 });
  assert.match(out, /k2@x\.ch/);
  assert.match(out, /k3@x\.ch/);
  assert.doesNotMatch(out, /k1@x\.ch|k4@x\.ch/);
});

test('die zweite Bestätigung gilt am anderen Konto; schwach und offen sind gesagt', async () => {
  const eight = await html('CompanyLogins', { company: 8 });
  assert.match(eight, /Zweite Bestätigung am Google-Konto/);
  assert.match(eight, /Nur mit Passwort geschützt/);
  assert.doesNotMatch(eight, /noch offen/);
  const nine = await html('CompanyLogins', { company: 9 });
  assert.equal(nine.split('Zweite Bestätigung noch offen').length, 2);        // nur das Passwort, nicht der Passkey
});

test('die Gesamtliste zeigt alle und zählt je Frage', async () => {
  const out = await html('AllLogins');
  assert.equal(out.split('erp-login').length - 1, ROWS.length);
  for (const word of ['An Google 1', 'Am Handy 1', 'Offen 2']) assert.ok(out.includes(word), word);
  assert.match(out, /SMS oder Anruf \| .*\+41 79 000 00 00/);
});
