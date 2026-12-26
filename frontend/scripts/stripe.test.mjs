// Die Website lädt Stripe.js selbst (ohne das Paket) – dieselbe Fassung wie das ERP, sonst fehlt ihr das Zahlfeld.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');

test('Website und ERP laden dieselbe Fassung von Stripe.js', () => {
  const train = /RELEASE_TRAIN = '(\w+)'/.exec(read('../node_modules/@stripe/stripe-js/dist/index.mjs'))?.[1];
  assert.ok(train, 'das Paket nennt seine Fassung nicht mehr');
  assert.match(read('../../website/src/scripts/shop.ts'), new RegExp(`https://js\\.stripe\\.com/${train}/stripe\\.js`));
});
