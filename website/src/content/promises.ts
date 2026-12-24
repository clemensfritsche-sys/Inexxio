/**
 * ►►► Die Versprechen – an EINER Stelle. ◄◄◄
 *
 * ① INEXXIO Funktionsgarantie – für alles, was wir bauen, warten oder reparieren (Krane, Fahrmischer,
 * Spezialmaschinen) · ② INEXXIO 365 – keine Garantie, sondern Service zur festen Monatsrate, nur auf
 * Offerte · ③ die Gratis-Inspektion als leiser Einstieg.
 * Gezeigt werden sie als die drei Karten (components/home/Guarantees.astro) und in den Fragen.
 *
 * Regeln: **Jedes Versprechen passt zu den AGB (Ziffer 11)** – wer das eine ändert, ändert das andere.
 * Wo «50 %» oder «die Hälfte» steht, steht der Höchstbetrag (`{{promises.refundMax}}`, config/site.mjs).
 * Keine Preise, kein «Abo», keine Markenaufzählung. Verbotene Wörter prüft scripts/check-site.mjs
 * (FORBIDDEN, FORBIDDEN_WORDS).
 */
import type { Faq } from './types';
import { t } from '../i18n/t.mjs';

export type PromiseKey = 'garantie' | 'inexxio365' | 'erstservice';

export interface PromiseItem {
  label: string;
  title: string;
  /** Wohin die Karte führt (ohne: die Fragen der Seite). */
  href?: string;
}

export const promises = t('promises', {
  title: 'Es funktioniert. Mit Garantie.',
  lead: 'Unser Versprechen für alles, was wir bauen, warten oder reparieren. Auf Wunsch dazu: Service zur festen Monatsrate.',
  items: {
    garantie: {
      label: 'INEXXIO Funktionsgarantie',
      title: 'Funktioniert garantiert. Sonst die Hälfte zurück, bis {{promises.refundMax}}.',
    },
    inexxio365: {
      label: 'INEXXIO 365',
      title: 'Feste Monatsrate, vereinbarte Reparaturen inbegriffen. Auf Offerte.',
      href: '/krantechnik/kranservice#inexxio-365',
    },
    erstservice: {
      label: 'Lernen Sie uns kennen',
      title: 'Die erste Inspektion ist gratis.',
      href: '#anfrage',
    },
  } satisfies Record<PromiseKey, PromiseItem>,
});

/** Wie die Garantien funktionieren – kurz; massgebend sind die AGB (Ziffer 11). Jede Seite wählt, was passt. */
export const promiseFaq = t('promises', {
  erstservice: {
    q: 'Was ist in der Gratis-Inspektion enthalten?',
    a: 'Wir schauen uns Ihre Maschine an und sagen Ihnen offen, was wir sehen: Fahrmischer, Krane und Spezialmaschinen, einmal pro Kunde gratis. Es ist eine Sichtkontrolle ohne Zerlegen, kein Nachweis der Sicherheit. Reparaturen, Teile und vorgeschriebene Prüfungen sind nicht dabei. Kostet die Anfahrt etwas, sagen wir es vorher.',
  },
  garantie: {
    q: 'Wie funktioniert die Funktionsgarantie?',
    a: 'Was in der Offerte steht, funktioniert. Sonst bessern wir nach, auf unsere Kosten. Gelingt es nicht, zahlen wir 50 % des Preises dieser Leistung zurück, ohne MWST und Gebühren Dritter, höchstens {{promises.refundMax}} je Auftrag. Das gilt für alles, was wir bauen, montieren, warten, reparieren oder modernisieren. Schreiben Sie uns innert 30 Tagen nach der Abnahme oder dem Abschluss der Arbeit.\n\nDie Garantie ist freiwillig, Ihre gesetzlichen Rechte bleiben und kosten Sie nichts. Sie gilt nicht für Vermietung, Kranarbeit mit Bediener, INEXXIO 365 und reine Teilelieferungen. Alle Bedingungen stehen in den [AGB, Ziffer 11](/agb).',
  },
  inexxio365: {
    q: 'Was ist INEXXIO 365?',
    a: 'Service zu einer festen Monatsrate. Welche Arbeiten enthalten sind und bis zu welchem Betrag pro Jahr wir Reparaturen und Teile übernehmen, steht in Ihrer Offerte. Was darüber liegt, offerieren wir Ihnen zuerst. Steht die Maschine wegen eines gedeckten Defekts still, entfällt die Rate ab Ihrer Meldung.\n\nSie und wir können mit 30 Tagen Frist auf ein Monatsende kündigen, wenn die Offerte nichts anderes sagt. INEXXIO 365 gibt es zurzeit in der Schweiz und in Liechtenstein.',
  },
} satisfies Record<string, Faq>);
