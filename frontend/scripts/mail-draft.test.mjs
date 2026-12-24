/**
 * ►►► **Die Anzahlung der Offerte geht mit der Mail mit** (R1 Punkt 4, Befund F2). ◄◄◄
 *
 * «Freigeben und senden» einer Offerte schickte `percent` und `amount` als `null` – der Dienst setzte den Anteil
 * der Fassung ein (eingegeben 1'000, auf dem Papier 710.22). Gefahren gegen die echte Quelle `lib/mail-draft.ts`:
 * Vorschau, «Ohne Mail stellen» und die Mail kommen aus EINER Stelle (`offerBody`), und `paperBody` gibt den
 * Anteil jedem Papier mit, das einen trägt. Backend: `test_offer_mail_keeps_deposit_amount`.
 *
 *     node --test scripts/mail-draft.test.mjs
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { load } from './lib/source.mjs';

const { greetingFor, openGap, paperBody, offerBody, withoutGreeting } = await load('lib/mail-draft.ts', {});
const order = { object_id: 100000001, name: 'Auftrag' };

test('die Offerte bringt ihre Anzahlung in die Mail – als Betrag und als Prozent', () => {
  const { body, draft } = offerBody('2027-01-31', { percent: null, amount: '1000' });
  const mail = paperBody({ ...draft, order, service_from: '', service_to: '' });
  assert.equal(mail.amount, '1000');
  assert.equal(mail.amount, body.deposit_amount);
  assert.equal(mail.valid_until, body.valid_until);
  const pct = offerBody('2027-01-31', { percent: 40, amount: null });
  assert.equal(paperBody({ ...pct.draft, order, service_from: '', service_to: '' }).percent, 40);
});

test('ein Papier ohne Anteil schickt keinen', () => {
  const mail = paperBody({ paper: 'invoice', order, service_from: '', service_to: '', percent: 30, amount: '5' });
  assert.equal(mail.percent, null);
  assert.equal(mail.amount, null);
});

test('die vorbelegte Anrede bleibt nicht in der Notiz – eine selbst geschriebene schon', () => {
  assert.equal(withoutGreeting(greetingFor('Kim Probe'), 'Kim Probe'), '');
  assert.equal(withoutGreeting(`${greetingFor('Kim Probe')}Liefert nur dienstags`, 'Kim Probe'), 'Liefert nur dienstags');
  assert.equal(withoutGreeting('Guten Tag zusammen', 'Kim Probe'), 'Guten Tag zusammen');
  assert.equal(withoutGreeting(greetingFor('Kim Probe', 'Bonjour'), 'Kim Probe', 'Bonjour'), '');   // in der Sprache der Mail
});

test('was die KI nicht wusste, hält die Mail auf', () => {
  assert.equal(openGap('Wir kommen am [prüfen: Datum] um 8 Uhr.'), 'Datum');
  assert.equal(openGap('[prüfen:]'), '');
  assert.equal(openGap('Bitte prüfen: der Kran [2].'), null);
});
