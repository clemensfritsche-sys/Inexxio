/**
 * ►►► **Die Datums-Ausgabe hat einen Wächter je Stufe** (Testnotiz #1014). ◄◄◄
 *
 * *«Dies ist bereits die dritte Meldung zu dieser Regel. Sichere die Funktion mit Unit-
 * Tests für alle Stufen ab.»*
 *
 * **Der gemeldete Fehler lag nicht in dieser Funktion**, und das ist der Grund, warum es
 * ihn dreimal gab: `when()` bekam einen **reinen Tag** (`booked_on`, «2026-09-16») und
 * antwortete korrekt «Heute» – aus einem Datum ohne Uhrzeit lässt sich «vor 5 Minuten»
 * nicht ableiten, und es zu erfinden wäre schlimmer. Gefehlt hat der **Zeitpunkt**; er
 * reist jetzt als `booked_at` mit. Diese Prüfungen halten beides fest: jede Stufe **und**
 * die Regel, dass ein reiner Tag die Stunden-Kaskade überspringt.
 *
 * Gefahren mit dem Node-eigenen Testläufer gegen die **echte** Quelle – `src/lib/when.ts`
 * wird mit dem TypeScript des Hauses transpiliert, nicht nachgebaut: eine zweite Fassung
 * wäre genau die Stelle, an der ein Wächter grün bleibt, während die Oberfläche etwas
 * anderes tut.
 *
 *     node --test scripts/when.test.mjs
 */

import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';

const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(resolve(here, '../src/lib/when.ts'), 'utf8');
const js = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 },
}).outputText;
const { when, whenDay, day, daySpan, whenTitle, formatWhen, happened, NOTHING, parseDay, typeDay } =
  await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

/** Der feste Bezugspunkt aller Prüfungen – ein Zeitpunkt, keine Uhr. */
const NOW = new Date(2026, 8, 16, 17, 58, 30);
const at = (...a) => new Date(...a);

test('gerade eben – darunter ist jede Zahl eine erfundene Genauigkeit', () => {
  assert.equal(when(at(2026, 8, 16, 17, 58, 0), NOW), 'gerade eben');
  assert.equal(when(at(2026, 8, 16, 17, 58, 29), NOW), 'gerade eben');
});

test('Minuten – die Stufe, die dreimal gemeldet wurde', () => {
  assert.equal(when(at(2026, 8, 16, 17, 53, 30), NOW), 'vor 5 Minuten');
  assert.equal(when(at(2026, 8, 16, 17, 57, 20), NOW), 'vor 1 Minute');
  assert.equal(when(at(2026, 8, 16, 17, 0, 0), NOW), 'vor 58 Minuten');
});

test('Stunden – und der Singular ist eine Angabe, keine Rechnung', () => {
  assert.equal(when(at(2026, 8, 16, 14, 58, 30), NOW), 'vor 3 Stunden');
  assert.equal(when(at(2026, 8, 16, 16, 58, 30), NOW), 'vor 1 Stunde');
});

test('Gestern beginnt, wo Stunden zu zählen aufhört', () => {
  // 20 Stunden her war gestern *und* ist «vor 20 Stunden» – die genauere Aussage gewinnt.
  assert.equal(when(at(2026, 8, 15, 21, 58, 30), NOW), 'vor 20 Stunden');
  assert.equal(when(at(2026, 8, 15, 10, 0, 0), NOW), 'Gestern');
});

test('Tage – vorwärts wie rückwärts', () => {
  assert.equal(when(at(2026, 8, 13, 10, 0, 0), NOW), 'vor 3 Tagen');
  // Morgen früh ist noch keine 24 Stunden hin – dort gewinnt weiterhin die Stunde.
  assert.equal(when(at(2026, 8, 17, 10, 0, 0), NOW), 'in 16 Stunden');
  assert.equal(when(at(2026, 8, 17, 23, 0, 0), NOW), 'Morgen');
  assert.equal(when(at(2026, 8, 21, 10, 0, 0), NOW), 'in 5 Tagen');
});

test('älter als eine Woche: das Datum – die Jahreszahl nur, wenn sie etwas sagt', () => {
  assert.equal(when(at(2026, 6, 13, 10, 0, 0), NOW), '13. Juli');
  assert.equal(when(at(2025, 8, 13, 10, 0, 0), NOW), '13. Sep. 2025');
  assert.equal(when(at(2026, 10, 1, 10, 0, 0), NOW), '1. Nov.');
});

test('ein reiner Tag überspringt die Stunden-Kaskade', () => {
  // Genau das war #1014: aus «2026-09-16» lässt sich «vor 5 Minuten» nicht ableiten.
  assert.equal(when('2026-09-16', NOW), 'Heute');
  assert.equal(when('2026-09-15', NOW), 'Gestern');
  assert.equal(when('2026-09-13', NOW), 'vor 3 Tagen');
});

test('ein reiner Tag ist ein Kalendertag, keine UTC-Mitternacht', () => {
  // Als UTC gelesen wäre «2026-09-16» in der Schweiz der Vortag um 02:00.
  assert.equal(day('2026-09-16'), '16.09.2026');
});

test('day() sagt den Tag auf dem Papier, nie eine Aussage', () => {
  assert.equal(day(at(2026, 8, 16, 17, 58)), '16.09.2026');
  assert.equal(day(at(2026, 0, 3)), '03.01.2026');
});

test('ohne Wert steht «—» da, und es gibt keinen leeren Hover', () => {
  assert.equal(when(null, NOW), NOTHING);
  assert.equal(when(undefined, NOW), NOTHING);
  assert.equal(when('', NOW), NOTHING);
  assert.equal(day(null), NOTHING);
  assert.equal(whenTitle(null), undefined);
  assert.equal(whenTitle('quatsch'), undefined);
});

test('die Tatsache steht immer im Hover – formatWhen gibt beides', () => {
  const w = formatWhen(at(2026, 8, 16, 17, 53, 30), NOW);
  assert.equal(w.text, 'vor 5 Minuten');
  assert.equal(w.title, '16.09.2026, 17:53');
});

test('die Wörter stehen im Modul, nicht im ICU', () => {
  // «Sep.» ↔ «Sept.» je nach ICU-Fassung wäre derselbe Fehler wie beim Tausender-Trenner:
  // server- und clientseitig verschieden gerendert wirft React die Seite weg.
  assert.equal(when(at(2025, 8, 13), NOW), '13. Sep. 2025');
  assert.equal(when(at(2025, 2, 13), NOW), '13. März 2025');
});

test('happened() stellt die Zeit vor den Vorgang (#1052)', () => {
  // *«Zeit und dann Status – beispielsweise ‹gerade eben zugesagt›.»*
  assert.equal(happened(at(2026, 8, 16, 17, 58, 10), 'zugesagt', NOW).text,
               'Gerade eben zugesagt');
  assert.equal(happened(at(2026, 8, 13), 'offeriert', NOW).text, 'Vor 3 Tagen offeriert');
  assert.equal(happened(at(2026, 8, 15), 'angenommen', NOW).text, 'Gestern angenommen');
  // Eine Ziffer bleibt eine Ziffer – gross geschrieben wird genau ein Zeichen.
  assert.equal(happened(at(2025, 8, 13), 'offeriert', NOW).text,
               '13. Sep. 2025 offeriert');
  // Und die Tatsache steht im Hover, wie bei jeder Aussage dieses Moduls.
  assert.equal(happened(at(2026, 8, 13), 'offeriert', NOW).title, '13.09.2026, 00:00');
});

test('happened() ohne Zeitpunkt sagt nur, was war', () => {
  // «— offeriert» wäre eine Aussage über ein Datum, das es nicht gibt.
  assert.equal(happened(null, 'offeriert', NOW).text, 'offeriert');
  assert.equal(happened(null, 'offeriert', NOW).title, undefined);
});

test('whenDay() nennt den Kalendertag, nicht die Stunden (F-49)', () => {
  // Die Trennzeile eines Verlaufs fragt nach dem Tag: eine Nachricht von vor drei
  // Stunden steht unter «Heute», nicht unter «vor 3 Stunden».
  assert.equal(whenDay(at(2026, 8, 16, 14, 58, 30), NOW), 'Heute');
  assert.equal(whenDay(at(2026, 8, 15, 23, 50, 0), NOW), 'Gestern');
  assert.equal(whenDay(at(2026, 8, 13, 9, 0, 0), NOW), 'vor 3 Tagen');
  assert.equal(whenDay(null, NOW), NOTHING);
});

test('parseDay liest ein Datum, wie man es tippt – immer Tag.Monat (B40)', () => {
  // Bug-Form: nur genau «TT.MM.JJJJ» ging; «3.12» oder «031226» wiesen das Feld ab.
  assert.equal(parseDay('3.12.2026', NOW), '2026-12-03');
  assert.equal(parseDay('03.12.26', NOW), '2026-12-03');
  assert.equal(parseDay('3.12', NOW), '2026-12-03');
  assert.equal(parseDay('3.12.', NOW), '2026-12-03');
  assert.equal(parseDay('031226', NOW), '2026-12-03');
  assert.equal(parseDay('03122026', NOW), '2026-12-03');
  assert.equal(parseDay('0312', NOW), '2026-12-03');
  assert.equal(parseDay('31.02.2026', NOW), null, 'Einen Tag, den es nicht gibt, gibt es nicht.');
  assert.equal(parseDay('12/03/2026', NOW), null);
});

test('typeDay setzt die Punkte beim Tippen, wie die Uhrzeit ihren Doppelpunkt', () => {
  const typed = (keys) => [...keys].reduce((v, k) => typeDay(v, v + k), '');
  assert.equal(typed('031226'), '03.12.26');
  assert.equal(typed('03122026'), '03.12.2026');
  assert.equal(typed('3.12'), '3.12.');
  assert.equal(typeDay('03.12.', '03.12'), '03.12', 'Beim Löschen kommt der Punkt nicht zurück.');
});

test('jede Schreibweise eines Geburtstags wird TT.MM.JJJJ – getippt wie eingefügt', () => {
  // Bug-Form (Rückmeldung 22.11.2026, damals «kt-section.maskDate»): «17/12/1997» wurde zu «17.121997».
  const typed = (keys) => [...keys].reduce((v, k) => typeDay(v, v + k), '');
  for (const raw of ['17/12/1997', '17.12.1997', '17121997', '17-12-1997', '17 12 1997']) {
    assert.equal(typed(raw), '17.12.1997', raw);
    assert.equal(typeDay('', raw), '17.12.1997', `eingefügt: ${raw}`);
  }
  assert.equal(typed('1.5.1980'), '1.5.1980');
  assert.equal(typed('17.12.19971'), '17.12.1997', 'das Jahr hat vier Ziffern');
  assert.equal(parseDay(typed('1/5/1980'), NOW), '1980-05-01');
});

test('daySpan – ein Tag oder eine Spanne, das gemeinsame Jahr einmal', () => {
  assert.equal(daySpan('2026-12-19'), '19.12.2026');
  assert.equal(daySpan('2026-12-19', '2026-12-19'), '19.12.2026', 'gleicher Tag ist keine Spanne');
  assert.equal(daySpan('2026-12-01', '2026-12-15'), '01.12.–15.12.2026');
  assert.equal(daySpan('2026-12-20', '2027-01-05'), '20.12.2026–05.01.2027');
  assert.equal(daySpan(''), NOTHING);
});
