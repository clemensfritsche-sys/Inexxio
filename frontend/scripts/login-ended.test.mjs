/**
 * ►►► **Eine Anmeldung, die nicht mehr gilt, führt einmal zur Anmeldung – ohne Kreis.** ◄◄◄
 *
 * Der Server antwortet 401 mit `login_again` (`core/auth`): jeder Weg zum Server meldet es an EINE Stelle
 * (`api.setLoginEnded`), `/login` zeigt dann den Dialog statt weiterzuleiten, und `AuthGate` wartet auf das
 * Abmelden, statt ins Konto zu führen. Ein anderes 401 meldet niemanden ab.
 *
 *     node --test scripts/login-ended.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const React = (await import('react')).default;
const { createRoot } = (await import('react-dom/client')).default;
const { api, loginEnded, ApiError } = await load('lib/api.ts');

const refuse = (code) => new Response(JSON.stringify({ detail: 'Bitte neu anmelden.', code }),
  { status: 401, headers: { 'Content-Type': 'application/json' } });

globalThis.window ??= globalThis;
const store = new Map();
const storage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: (k) => store.delete(k) };
Object.defineProperty(globalThis, 'sessionStorage', { value: storage, configurable: true });
Object.defineProperty(globalThis, 'localStorage', { value: storage, configurable: true });
globalThis.location = { pathname: '/erp', search: '?open=100000001', origin: 'https://x', replace() {} };

test('jeder Weg zum Server meldet das Ende – mit dem Satz, ein anderes 401 nicht', async () => {
  let ended = 0;
  api.setLoginEnded(() => { ended += 1; });
  const paths = {
    lesen: () => api.getMe(),
    gespräch: () => api.say('Hallo'),
    schreiben: () => api.signOutEverywhere(null),
  };
  for (const [name, call] of Object.entries(paths)) {
    api.forgetMe();
    ended = 0;
    globalThis.fetch = async () => refuse('login_again');
    await assert.rejects(call, (e) => loginEnded(e) && e.message === 'Bitte neu anmelden.', name);
    assert.equal(ended, 1, name);
    api.forgetMe();
    ended = 0;
    globalThis.fetch = async () => refuse('unauthorized');
    await assert.rejects(call, (e) => e instanceof ApiError && !loginEnded(e), name);
    assert.equal(ended, 0, `${name}: ein gewöhnliches 401 meldet niemanden ab`);
  }
});

test('der Satz im Dialog kommt genau einmal, der Rückweg ist die Seite, auf der man war', async () => {
  const { loginAgain, sayLoginAgain, toLogin } = await load('lib/login-target.ts');
  assert.equal(loginAgain(), false);
  sayLoginAgain();
  assert.equal(loginAgain(), true);
  assert.equal(loginAgain(), false);
  let went;
  toLogin((p) => { went = p; });
  assert.equal(went, `/login?from=${encodeURIComponent('/erp?open=100000001')}`);
});

const w = globalThis.__end = { onAuth: null, went: [], fail: null, role: 'employee' };
const stubs = {
  '@/lib/firebase': 'export const onAuthChange = (cb) => { globalThis.__end.onAuth = cb; return () => {}; };',
  '@/lib/api': `export const loginEnded = (e) => e.code === 'login_again';
    export const api = { getMe: async () => { if (globalThis.__end.fail) throw globalThis.__end.fail; return { role: globalThis.__end.role }; } };`,
  '@/lib/account-cache': 'export const cachedRole = () => null; export const rememberRole = () => {};',
  '@/lib/login-target': `export const framed = () => false; export const isSafeTarget = () => false; export const loginTarget = () => '/erp';
    export const goTo = (p) => globalThis.__end.went.push(p); export const toLogin = () => globalThis.__end.went.push('/login?from');`,
  '@/components/auth/login-dialog': `export const LoginDialog = () => { globalThis.__end.went.push('dialog'); return null; };`,
  '@/components/erp/skeleton': 'export const Skeleton = () => null;',
  '@/lib/lang': 'export const useT = () => (s) => s; export const withLang = (p) => p;',
  'next/navigation': 'const router = { replace: (p) => globalThis.__end.went.push(p) }; export const useRouter = () => router;',
};
globalThis.IS_REACT_ACT_ENVIRONMENT = true;
globalThis.window.addEventListener ??= () => {};
globalThis.window.removeEventListener ??= () => {};
globalThis.document ??= { createElement: () => ({}), addEventListener() {}, activeElement: null };
globalThis.HTMLIFrameElement ??= class {};

/** Ein Bauteil einhängen, eine Person anmelden – was danach geschah. */
async function run(C, props, fail) {
  w.went = [];
  w.fail = fail;
  const doc = { nodeType: 9, addEventListener() {}, removeEventListener() {} };
  doc.ownerDocument = doc;
  doc.defaultView = globalThis;
  const node = () => ({ nodeType: 1, nodeName: 'DIV', tagName: 'DIV', namespaceURI: 'http://www.w3.org/1999/xhtml', style: {},
    ownerDocument: doc, addEventListener() {}, removeEventListener() {}, setAttribute() {}, removeAttribute() {},
    appendChild() {}, removeChild() {}, insertBefore() {} });
  doc.createElement = node;
  const root = createRoot(node());
  await React.act(() => root.render(React.createElement(C, props)));
  await React.act(() => w.onAuth({ uid: 'u1' }));
  const went = [...w.went];
  await React.act(() => w.onAuth(null));
  const after = w.went.slice(went.length);
  await React.act(() => root.unmount());
  return { went, after };
}
const ENDED = Object.assign(new Error('Bitte neu anmelden.'), { code: 'login_again' });

test('/login zeigt den Dialog, statt im Kreis weiterzuleiten', async () => {
  const { default: Page } = await load('app/(auth)/login/page.tsx', stubs);
  const { went } = await run(Page, {}, ENDED);
  assert.ok(went.length && went.every((x) => x === 'dialog'), String(went));
  assert.deepEqual((await run(Page, {}, null)).went, ['/erp'], 'wer gültig angemeldet ist, geht weiter');
});

test('AuthGate wartet auf das Abmelden und führt dann zur Anmeldung', async () => {
  const { AuthGate } = await load('components/auth/auth-gate.tsx', stubs);
  const { went, after } = await run(AuthGate, { staffOnly: true, children: null }, ENDED);
  assert.deepEqual(went, []);
  assert.deepEqual(after, ['/login?from']);
  assert.deepEqual((await run(AuthGate, { staffOnly: true, children: null }, new Error('aus'))).went, ['/konto']);
});
