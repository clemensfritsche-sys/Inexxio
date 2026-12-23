/**
 * ►►► **Kleines aus der Klickprüfung, das wiederkommen könnte** (H1, H7, H9, H12; 22.12.2026) ◄◄◄
 *
 * Bug-Formen: graue Felder auf grauem Kasten – man sah sie nicht (`.erp-box` macht sie weiss) · der Lohn stand vor dem
 * Namen · «1/3 | 23. Dez.» in «Jetzt» sagte nicht, was das Datum ist · hinter «Mehr» lag etwas, ohne dass man es sah.
 *
 *     node --test scripts/order-page.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { files, find, line, load, parse, read, ts } from './lib/source.mjs';

const FIELDS = /^(Field|DayField|ObjectSelect|AddressField|PersonField|SelectField)$/;
const greyBoxes = (sf) => find(sf, (n) => ts.isJsxElement(n)
  && n.openingElement.attributes.properties.some((a) => a.name?.getText() === 'style' && /background: 'var\(--bg-2\)'/.test(a.getText()))
  && find(n, (m) => ts.isJsxSelfClosingElement(m) && FIELDS.test(m.tagName.getText())).length > 0);

test('Felder in einem grauen Kasten stehen in `.erp-box` – dort sind sie weiss', () => {
  const bad = files('.').filter((f) => /^components\/erp\/.*\.tsx$/.test(f))
    .flatMap((f) => greyBoxes(parse(f)).map((n) => `${f}:${line(n)}`));
  assert.deepEqual(bad, []);
  const bug = parse("const x = <div style={{ background: 'var(--bg-2)', padding: 12 }}><p><Field name=\"a\" /></p></div>;", { text: true });
  assert.equal(greyBoxes(bug).length, 1);
  assert.match(read('app/globals.css'), /\.kt-input, \.kt-box \{[^}]*background-color: var\(--bg-1\);/);
});

test('an der Person kommt der Lohn nach Person, Adressen und Firma', () => {
  const text = read('components/erp/user-detail.tsx');
  const form = parse('components/erp/user-detail.tsx');
  const [profile] = find(form, (n) => ts.isJsxElement(n) && n.openingElement.tagName.getText() === 'ProfileForm');
  assert.ok(profile && /<Pay\w+/.test(profile.getText()), 'der Lohn steht in ProfileForm');
  const body = text.slice(text.indexOf('function ProfileForm'));
  const at = (s) => { const i = body.indexOf(s); assert.ok(i > 0, s); return i; };
  assert.ok(at('title="Person"') < at('title="Firma"') && at('title="Firma"') < at('{children}'));
});

const when = await load('lib/when.ts', {});
const now = new Date(2026, 11, 22, 9, 0);
test('ein Datum in «Jetzt» trägt sein Wort', () => {
  assert.equal(when.planned('2026-12-23', null, now), 'Termin morgen');
  assert.equal(when.planned('2026-12-28', '2026-12-30', now), 'Termin 28. Dez. bis 30. Dez.');
  assert.equal(when.sinceDay('2026-12-22', now), 'seit heute');
  assert.equal(when.sinceDay('2026-12-19', now), 'seit 19. Dez.');      // nie «seit vor 3 Tagen»
  assert.equal(when.sinceDay('2026-12-28', now), 'ab 28. Dez.');
  assert.equal(when.sinceDay(null, now), null);
});

const { checkExtras, emptyCheck } = await load('lib/template-draft.ts', {});
test('was hinter «Mehr» gewählt ist, steht in seiner Zeile', () => {
  assert.equal(checkExtras(emptyCheck()), '');
  assert.equal(checkExtras({ ...emptyCheck(), form: 'number', by: 'other', photo_ok: true, meter: true, sample: '3' }),
    'auch am Foto | Zählerstand | 3 Stück je Los');
  // Was es bei dieser Form nicht gibt, steht auch nicht da.
  assert.equal(checkExtras({ ...emptyCheck(), form: 'text', meter: true, sample: '3' }), '');
});
