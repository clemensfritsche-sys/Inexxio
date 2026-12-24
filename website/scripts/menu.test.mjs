// Gegenprobe zu scripts/menu-rules.mjs: jede Regel schlägt bei ihrer Bug-Form an.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { menuProblems } from './menu-rules.mjs';

const img = '<img src="/_astro/x.webp" alt="" loading="lazy" data-menu-img>';
const page = ({ sub = '<a href="/k/a">A</a><a href="/k/b">B</a>', main = '<a href="/service">S</a>', pic = img, tel = 2 } = {}) => `
  <header class="site-header"><nav class="nav x"><a href="/k">K</a><a href="/k/a">A</a><a href="/k/b">B</a><a href="/service">S</a></nav>
  <div class="mnav x" id="menue">${'<a href="tel:+41">T</a>'.repeat(tel)}<a href="/login" rel="nofollow">L</a><a data-mnav-in="menue-sprache">DE</a>
  <div class="mnav__levels x"><nav class="mlv x"><a href="/k" data-mnav-in="menue-k">${pic}K</a>${main}</nav>
  <nav class="mlv mlv--sub x" id="menue-k"><a href="/k">Alles</a>${sub}</nav>
  <nav class="mlv mlv--sub x" id="menue-sprache"><a href="/fr" hreflang="fr-CH">Français</a></nav></div>
  <div class="mnav__foot x"></div></div></header>`;

test('dieselben Seiten wie der Kopf, hinein nur mit Unterseiten – in Ordnung', () => {
  assert.deepEqual(menuProblems(page()), []);
});

test('jede Bug-Form schlägt an', () => {
  assert.match(menuProblems('<header></header>').join(), /fehlt im Kopf/);
  assert.match(menuProblems(page({ main: '' })).join(), /«\/service» fehlt/);
  assert.match(menuProblems(page({ main: '<a href="/service">S</a><a href="/shop">X</a>' })).join(), /«\/shop» steht nicht im Kopf/);
  assert.match(menuProblems(page({ sub: '<a href="/k/a">A</a>' })).join(), /nur eine Seite/);
  assert.match(menuProblems(page().replace('data-mnav-in="menue-k"', '')).join(), /öffnet niemand/);
  assert.match(menuProblems(page({ main: '<a href="/service" data-mnav-in="menue-service">S</a>' })).join(), /«menue-service» gibt es nicht/);
  assert.match(menuProblems(page().replace('<a href="/k">Alles</a><a href="/k/a">A</a>', '<a href="/k/a">A</a><a href="/k">Alles</a>')).join(), /statt der Übersicht «\/k»/);
  assert.match(menuProblems(page({ tel: 1 })).join(), /1-mal Anrufen/);
  assert.match(menuProblems(page({ pic: '<img src="/x.webp" alt="">' })).join(), /lädt mit der Seite/);
});
