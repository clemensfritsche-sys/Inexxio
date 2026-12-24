/**
 * Startseite – Texte, in der Reihenfolge der Sektionen (src/pages/index.astro).
 * Werte aus der Konfiguration mit {{…}}.
 */
import type { Faq } from './types';
import { handoverLead } from './uebergabe';
import { promiseFaq } from './promises';
import { t } from '../i18n/t.mjs';

export const start = t('start', {
  title: '{{brand.name}}: Fahrmischer, Krane, Spezialmaschinen',
  description:
    'Krane nach Mass und INEXXIO 365, Trommeltausch für Fahrmischer, Spezialmaschinen für den Bau – mit Funktionsgarantie. Aus {{address.home}}.',

  /** Bühne: Video (oder Foto), wenig Text. */
  hero: {
    eyebrow: 'Seit {{history.founded}} | {{address.town}}',
    h1: 'Fahrmischer, Krane und Spezialmaschinen.',
    sub: 'Mit Funktionsgarantie.',
    photo: 'heukran-einsatz',
  },

  /** Ein Satz je Bereich – auf seiner Karte. */
  entries: {
    krantechnik: 'Krane nach Mass, auch um Ecken und über Steigungen. Kranservice und Heukrananlagen.',
    fahrzeugtechnik: 'Neue Trommel statt neuer Fahrmischer.',
    spezialloesungen: 'Was kein Hersteller liefert, bauen wir.',
  } as Record<string, string>,

  areas: {
    h2: 'Drei Bereiche. Ein Ansprechpartner.',
    /** Reihenfolge der Karten – dieselbe wie in der Navigation (site.areas). */
    order: ['fahrzeugtechnik', 'krantechnik', 'spezialloesungen'],
    /** Knopf in der Karte (schmal). */
    go: {
      krantechnik: 'Zur Krantechnik',
      fahrzeugtechnik: 'Zur Fahrzeugtechnik',
      spezialloesungen: 'Zu den Speziallösungen',
    } as Record<string, string>,
  },

  /** Speziallösungen – die Felder kommen aus content/spezialloesungen.ts (scope). */
  special: {
    h2: 'Ihre Aufgabe. Unsere Lösung.',
    lead: 'Wenn kein Hersteller liefert, was Ihre Arbeit verlangt, bauen wir es – als Einzelstück oder Kleinserie.',
    cta: { label: 'Aufgabe schildern', href: '#anfrage' },
  },

  summary:
    '{{brand.name}} arbeitet in drei Bereichen. Fahrzeugtechnik: Trommeltausch und Verschleissteile für Fahrmischer. Krantechnik: Krane nach Mass, Kranservice und Heukrananlagen. Speziallösungen: Spezialmaschinen und Anbauten nach Mass. Für alles, was wir bauen, warten oder reparieren, gilt die Funktionsgarantie: Funktioniert es nicht wie vereinbart, bessern wir nach, sonst zahlen wir 50 % zurück, höchstens {{promises.refundMax}} je Auftrag. INEXXIO 365 ist Service zur festen Monatsrate, auf Offerte. Die erste Inspektion ist gratis. Der Standort ist in {{address.home}}.',

  why: {
    h2: 'Entwicklung, Produktion und Service aus einer Hand.',
    /** Grosse Zahlen: «Seit» darüber, Einheit daneben, ein Satz darunter. */
    figures: [
      { pre: 'Seit', figure: '{{history.founded}}', text: 'In {{address.town}} gegründet.' },
      { figure: '100', unit: '+', text: 'Krananlagen gebaut – darum kennen wir jedes Bauteil.' },
      { figure: '1', unit: 'Ansprechpartner', text: 'für Fahrmischer, Krane und Spezialmaschinen.' },
      { figure: '50', unit: '%', text: 'zahlen wir zurück, wenn es trotz Nachbesserung nicht funktioniert, bis {{promises.refundMax}} je Auftrag – die Funktionsgarantie.' },
    ] as { pre?: string; figure: string; unit?: string; text: string }[],
    quote: 'Ich führe weiter, was Heiri Steiner in {{history.experienceDative}} aufgebaut hat – und ergänze es dort, wo es Ihnen nützt.',
    caption: '{{people.owner.name}}, Maschinenbauingenieur – Erfahrung aus der Entwicklung von Liebherr-Bohrgeräten.',
    link: 'Mehr über uns',
    href: '/ueber-uns',
  },

  /** Leiser Hinweis gleich unter der Bühne – für alle, die schon eine HS-Anlage haben. */
  hsNote: { text: 'Sie haben eine Anlage von HS Steiner? Wir betreuen sie weiter – Service, Prüfung und Ersatzteile.', label: 'So geht es weiter', href: '/ueber-uns#uebergabe' },
  handover: {
    h2: 'Aus HS Steiner wird {{brand.name}}.',
    lead: handoverLead,
    short: 'Meine Kunden sind bei ihm in guten Händen.',
    /** Collage: in der Mitte Heiri und Clemens bei der Übergabe (freigestellt), davor links Heiri
     *  (der Übergebende), rechts Clemens. */
    photos: ['uebergabe-heiri-clemens', 'portraet-heiri', 'portraet-clemens-draussen'],
    link: 'Die ganze Geschichte',
    href: '/ueber-uns#uebergabe',
  },

  ratgeber: {
    h2: 'Ratgeber',
    lead: 'Kurz erklärt: Prüfpflicht, Heukran planen, Verschleiss.',
    /** Karussell: beginnt beim zweiten Artikel. Satz je Karte – kürzer als «kurz» im Artikel. */
    items: [
      { slug: 'kranpruefung-schweiz', photo: 'pruefung-hallenkran', text: 'Zu jedem Kran gehört ein Kranbuch. Alle Krane werden regelmässig von Kranfachleuten überprüft – Fahrzeug- und Turmdrehkrane zusätzlich von einem Kranexperten.' },
      { slug: 'heukrananlage-planen', photo: 'heukran-einsatz', text: 'Welche Bauform passt, entscheiden das Gebäude und die Arbeit. Wer im Winter plant, hat die Anlage vor dem ersten Schnitt in Betrieb.' },
      { slug: 'verschleissteile-fahrmischer', photo: 'fahrmischer-werkstatt', text: 'Rinne, Schurre, Trichter und Mischspiralen verschleissen mit jeder Fuhre. Ersetzen Sie ein Teil, bevor das Blech durch ist.' },
    ],
    all: 'Alle Ratgeber-Artikel',
  },

  faqHead: {
    h2: 'Häufige Fragen',
    lead: 'Was vor einer Anfrage am häufigsten gefragt wird.',
  },
  /** Kompakt: die Fragen, die vor einer Anfrage wirklich auftauchen – je mit ihrem Bild. */
  faq: [
    promiseFaq.garantie,
    promiseFaq.inexxio365,
    {
      q: 'Unsere Maschine steht still – was tun?',
      a: 'Rufen Sie direkt an: {{phone.link}}. Wir kümmern uns darum.',
    },
    {
      q: 'Ich bin Kunde von HS Steiner – was ändert sich?',
      a: 'Das Bewährte bleibt: derselbe Standort und dieselbe Telefonnummer. Ihre HS-Krananlage betreuen wir ohne Unterbruch weiter – ergänzt um Ingenieurwissen, wo es Ihnen nützt.',
    },
  ] satisfies Faq[],
});
