// Öffnungszeiten und Google-Maps-Profil: der Text der Kontaktseite und die Angaben für Suchmaschinen.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { hourLines } from '../src/lib/hours.mjs';
import { site } from '../src/config/site.mjs';
import { organization } from '../src/lib/seo.mjs';

const DE = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'];
const span = (days, opens, closes) => ({ days, opens, closes });

test('gleiche Tage auf einer Zeile, ein einzelner Tag ohne Strich, ohne Zeiten keine Zeile', () => {
  assert.deepEqual(hourLines([span([1, 2, 3, 4], '07:30', '12:00'), span([1, 2, 3, 4], '13:00', '17:00'), span([5], '07:30', '12:00')], DE),
    ['Mo–Do 07:30–12:00, 13:00–17:00', 'Fr 07:30–12:00']);
  assert.deepEqual(hourLines([], DE), []);
});

test('JSON-LD: Öffnungszeiten, Profil als hasMap und sameAs – und ohne Angabe gar nichts', () => {
  const { hours, mapsUrl } = site;
  try {
    site.hours = [span([1, 2, 3, 4, 5], '07:30', '17:00')];
    site.mapsUrl = 'https://maps.app.goo.gl/AbC123';
    const org = organization('https://www.example.ch');
    assert.deepEqual(org.openingHoursSpecification, [{ '@type': 'OpeningHoursSpecification',
      dayOfWeek: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'], opens: '07:30', closes: '17:00' }]);
    assert.equal(org.hasMap, site.mapsUrl);
    assert.deepEqual(org.sameAs, [site.mapsUrl]);
    assert.ok(org.alternateName.includes('HS Steiner'), 'das Google-Profil wurde von HS Steiner übernommen');
    site.hours = []; site.mapsUrl = '';
    const bare = organization('https://www.example.ch');
    for (const k of ['openingHoursSpecification', 'hasMap', 'sameAs']) assert.ok(!(k in bare), k);
  } finally { Object.assign(site, { hours, mapsUrl }); }
});
