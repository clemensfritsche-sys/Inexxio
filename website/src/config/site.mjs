// @ts-check
/**
 * ►►► DIE EINE QUELLE der Website. ◄◄◄
 *
 * Alles, was mehr als einmal vorkommt – Name, Telefon, Adresse, die drei Bereiche mit ihren
 * Unterseiten, Schalter –, steht hier und nur hier. Header, Footer, Kontaktseite, JSON-LD,
 * llms.txt, Sitemap, robots.txt und die Eingangsbestätigung des Formulars lesen
 * ausschliesslich daraus (die Bestätigung über `scripts/export-erp.mjs`). Kopf und Fuss
 * des Konto- und ERP-Bereichs sind die der Website selbst (`scripts/export-shell.mjs`).
 *
 * Ein Namenswechsel (z. B. «HS Steiner – Teil von INEXXIO») ist eine Änderung in
 * `brand` – Texte setzen den Namen über `{{brand.name}}` bzw. `{{brand.full}}` ein.
 *
 * Bewusst .mjs statt .ts: die Node-Skripte (Prüfung, Export für Formular und Konto-Kopf)
 * lesen dieselbe Datei ohne Übersetzungsschritt.
 */

import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { t } from '../i18n/t.mjs';

/**
 * ►►► Telefon, E-Mail, Anschrift, Öffnungszeiten und Google-Maps-Profil kommen aus dem ERP (Testnotiz #1094). ◄◄◄ `scripts/erp-contact.mjs`
 * holt beim Build die Angaben des Betreibers (`GET /api/v1/public/contact?country=`) und
 * legt sie hier ab; zur Laufzeit tauscht `src/scripts/contact.ts` sie gegen die des
 * Besucherlandes. Ohne ERP (lokal, CI-Prüfung) gelten die Vorgaben unten.
 * `SITE_ERP=0` liest sie bewusst nicht: der Abdruck für das Backend
 * (`scripts/export-erp.mjs`) ist der DB-freie Ausweg und baut auf den Vorgaben – sonst
 * hinge er davon ab, ob lokal gerade eine Datei aus einem früheren Build liegt.
 * @typedef {{ days: number[], opens: string, closes: string }} OpeningSpan  Wochentage 1 = Montag … 7 = Sonntag
 * @type {{ phone?: string | null, phone_e164?: string | null, email?: string | null,
 *   address?: { street: string, zip: string, city: string, country: string } | null,
 *   opening_hours?: OpeningSpan[], maps_url?: string | null }}
 */
const erp = (() => {
  if (process.env.SITE_ERP === '0') return {};
  const file = resolve(process.cwd(), 'src/config/erp-contact.json');
  try {
    return existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : {};
  } catch {
    return {};
  }
})();

/** Die Anschrift, wenn das ERP nicht erreichbar ist (lokal, CI). `geo`, Gemeinde und Kanton gehören zu ihr. */
const home = { street: 'Waldweg 1', zip: '9546', city: 'Tuttwil', country: 'CH' };
const seat = erp.address?.street && erp.address.zip && erp.address.city ? erp.address : home;

/** Werdegang von Clemens Fritsche – als Satz (JSON-LD, llms.txt). */
const ownerCareer = [
  'Maschinenbauingenieur',
  'Entwicklung von Bohrgeräten bei Liebherr',
  'Produkt- und Plattformmanagement im IoT-Umfeld',
  'Weiterbildung in Betriebswirtschaft',
];

/**
 * @typedef {{ label: string, href: string, text: string, photo: string, dd: string, illo: string }} SubPage
 * @typedef {{
 *   id: 'krantechnik' | 'fahrzeugtechnik' | 'spezialloesungen',
 *   label: string, href: string, overview: string, text: string, photo: string,
 *   dd: string, illo: string,
 *   ogTitle: string,
 *   industries: string,
 *   children: SubPage[],
 * }} Area
 */

/**
 * ►►► Die drei Bereiche – gleichwertig: gleich viel Platz, gleiche Gliederung, gleich starke
 * Texte. ◄◄◄ Kopf, Mobil-Menü, Fuss, Bereichskarten, JSON-LD (hasOfferCatalog) und llms.txt
 * entstehen daraus. Je Untermenü-Text höchstens eine Zeile (#1203). `industries` ist die
 * EINE Branchen-Zeile des Bereichs: auf der Startseite stehen alle drei, auf der
 * Bereichsseite nur ihre eigene.
 * @type {Area[]}
 */
/** Der Name der Unterseite «Krane nach Mass» – EIN Wert für Menü, Brotkrumen und Links. */
const kraneNachMass = 'Krane nach Mass';

const areas = [
  {
    id: 'fahrzeugtechnik',
    label: 'Fahrzeugtechnik',
    href: '/fahrzeugtechnik',
    overview: 'Alle Leistungen Fahrzeugtechnik',
    text: 'Trommeltausch und Verschleissteile für Fahrmischer.',
    photo: 'fahrmischer-werkstatt',
    dd: 'Trommeltausch und Verschleissteile für Fahrmischer.',
    illo: 'menu/trommeltausch',
    ogTitle: 'Neue Trommel statt neuer Fahrmischer.',
    industries: 'Betonwerke, Bau- und Transportunternehmen mit eigenen Fahrmischern.',
    children: [
      { label: 'Trommeltausch', href: '/fahrzeugtechnik/trommeltausch', text: 'Neue Trommel auf das bestehende Fahrgestell', photo: 'fahrmischer-werkstatt', dd: 'Neue Trommel statt neuer Fahrmischer.', illo: 'menu/trommeltausch' },
      { label: 'Verschleissteile', href: '/fahrzeugtechnik/verschleissteile', text: 'Auf Bestellung, schnell beschafft', photo: 'teil-auslaufrinne', dd: 'Rinne, Schurre und Trichter.', illo: 'menu/verschleissteile' },
    ],
  },
  {
    id: 'krantechnik',
    label: 'Krantechnik',
    href: '/krantechnik',
    overview: 'Alle Leistungen Krantechnik',
    text: 'Krane nach Mass, auch um Ecken und über Steigungen. Kranservice und Heukrananlagen.',
    photo: 'heukran-einsatz',
    dd: 'Krane nach Mass, auch um Ecken und über Steigungen. Kranservice und Heukrananlagen.',
    illo: 'menu/krane-nach-mass',
    ogTitle: 'Ihr Kran bleibt einsatzbereit. Darum kümmern wir uns.',
    industries: 'Recycling und Entsorgung, Sägewerke und Holzhandel, Stahlhandel und Metallbau, Betonwerke, Häfen und Clubs.',
    children: [
      { label: 'Heukrananlagen', href: '/krantechnik/heukrananlagen', text: 'Bestehende Anlagen betreuen, neue planen', photo: 'heukran-einsatz', dd: 'Ohne Kabine, bedient per Funk – passend zu Gebäude und Arbeit.', illo: 'menu/heukrananlagen' },
      { label: kraneNachMass, href: '/krantechnik/krane-nach-mass', text: 'Auch um Ecken, über Steigungen und Versätze', photo: 'reparatur-vor-ort', dd: 'Auch für schwierige Gebäude – selbst gebaut seit {{history.cranesSince}}.', illo: 'menu/krane-nach-mass' },
      { label: 'Kranservice', href: '/krantechnik/kranservice', text: 'Inspektion, Modernisierung, INEXXIO 365', photo: 'pruefung-hallenkran', dd: 'Prüfung, Wartung und Reparatur – jeder Einsatz mit Protokoll.', illo: 'menu/kranservice' },
    ],
  },
  {
    id: 'spezialloesungen',
    label: 'Speziallösungen',
    href: '/spezialloesungen',
    overview: 'Speziallösungen',
    text: 'Spezialmaschinen, Anbauten und Vorrichtungen nach Mass – für Krane, Fahrzeuge und Baumaschinen.',
    photo: 'arbeit-werkstatt',
    dd: 'Was kein Hersteller liefert, bauen wir – für Krane, Fahrzeuge und Baumaschinen.',
    illo: 'spezial-baumaschinen',
    ogTitle: 'Ihre Aufgabe. Unsere Lösung.',
    industries: 'Bauunternehmen und Spezialtiefbau mit eigener Geräteflotte, Vermieter und Händler von Baugeräten – und alle, deren Aufgabe kein Hersteller löst.',
    children: [],
  },
];

/**
 * Jeder Text geht durch `t()` (WEBSITE_PLAN Entscheid 136) – in einer anderen Sprache kommt er
 * übersetzt zurück. `keep`: Namen, Anschrift, Telefon, Pfade – Daten, keine Wörter.
 */
export const site = t('site', {
  brand: {
    name: 'INEXXIO',
    formerly: 'ehemals HS Steiner',
    /** Erste Nennung im Fliesstext. Nie in Titel, Beschreibung oder og:* – dort steht
        `name` allein (Weisung 24.10.2026, geprüft in check-site). */
    full: '{{brand.name}} ({{brand.formerly}})',
    /** Firmenname mit Rechtsform – Fuss, Impressum, JSON-LD. (Das Logo liegt in public/logo/, Logo.astro.) */
    legalName: 'INEXXIO GmbH',
    formerLegalName: 'HS Steiner Fahrzeug- und Kranbau GmbH',
    alternateNames: ['HS Steiner', 'HS Steiner Fahrzeug- und Kranbau GmbH', 'HS Krananlagen'],
    /** Abgrenzung für Suchmaschinen und KI-Assistenten. */
    notToConfuse: 'Nicht zu verwechseln mit inexio (Telekommunikation, Deutschland).',
    /** Wer wir sind, in einem Satz – JSON-LD (description) und llms.txt lesen ihn. */
    summary:
      'Fahrzeugtechnik, Krantechnik und Speziallösungen aus Tuttwil-Wängi TG: Krane nach Mass, Kranservice mit INEXXIO 365 und Heukrananlagen, Trommeltausch und Verschleissteile für Fahrmischer, Spezialmaschinen nach Mass für die Baustelle. Seit {{history.founded}}.',
    /** Claim – OG-Bild und llms.txt. */
    claim: 'Fahrmischer, Krane und Spezialmaschinen mit Funktionsgarantie. Ihr Problem. Unsere Lösung.',
    /** Das Vorschaubild beim Teilen der Startseite (scripts/make-assets.mjs), beschrieben für Menschen, die es nicht sehen. */
    ogAlt: '{{brand.name}}, Kranbau, Fahrzeugbau, Service: Fahrmischer, Heukran und Greiferzange',
    /** Die Zeile über dem Titel auf dem Vorschaubild von «Über uns». */
    ogEyebrow: '{{address.home}} | seit {{history.founded}}',
  },

  history: {
    founded: 1982,
    foundedText: 'Heiri Steiner gründet seinen Reparaturbetrieb in Tuttwil-Wängi und macht sich selbstständig.',
    cranesSince: 1985,
    cranesText: 'Die erste eigene Krananlage entsteht – für Landwirtschaft und Industrie, vorwiegend Sonderanfertigungen.',
    gmbhYear: 1993,
    /** Formulierung statt einer Zahl, die jedes Jahr nachgeführt werden müsste (Dativ: «nach über 40 Jahren»). */
    experienceDative: 'über 40 Jahren',
  },

  people: {
    owner: {
      name: 'Clemens Fritsche',
      role: 'Geschäftsführer',
      short: `${ownerCareer.join(', ')}.`,
    },
    founder: {
      name: 'Heiri Steiner',
      role: 'Gründer',
      /** Nur solange `features.heiriAdvisory` an ist – danach verschwindet der Satz überall. */
      advisory:
        'Heiri Steiner bleibt in der Übergangszeit beratend dabei.',
    },
  },

  /** Vorgabe – das ERP gewinnt (siehe oben). Eine Nummer für alles, auch bei Stillstand. */
  phone: erp.phone && erp.phone_e164
    ? { display: erp.phone, intl: erp.phone_e164, e164: erp.phone_e164 }
    : { display: '+41 52 378 22 47', intl: '+41 52 378 22 47', e164: '+41523782247' },
  email: {
    /** Aus dem ERP; ohne Angabe dort bleibt die bisherige erreichbar. */
    primary: erp.email || '',
    legacy: 'info@inexxio.com',
  },

  address: {
    street: seat.street,
    zip: seat.zip,
    city: seat.city,
    municipality: 'Wängi',
    canton: 'TG',
    country: seat.country,
    countryName: 'Schweiz',
  },
  geo: { lat: 47.4836, lng: 8.9357 },
  /** Öffnungszeiten – Vorgabe, das ERP gewinnt; leer = keine. Ausgeschrieben je Sprache in `lib/hours.mjs`. */
  hours: erp.opening_hours ?? /** @type {OpeningSpan[]} */ ([{ days: [1, 2, 3, 4, 5], opens: '07:30', closes: '17:00' }]),
  /** Das Profil auf Google Maps, nur aus dem ERP – unsichtbar, für Suchmaschinen (`lib/seo.mjs`). */
  mapsUrl: erp.maps_url || '',

  /**
   * Wo wir arbeiten: zuhause in Tuttwil-Wängi, im Einsatz überall (Rückmeldung 04.10.2026:
   * «uns nicht limitieren, ich will ja wachsen»). Keine Regionenliste, keine Grenzen.
   */
  area: {
    summary: 'in der Schweiz, in Deutschland und Österreich – und darüber hinaus, wo Sie uns brauchen',
  },

  promises: {
    /** «Wir melden uns innert …» */
    responseTime: 'kurzer Zeit',
  },

  marks: {
    /** Logo je Marke in src/assets/marken/<marke>.png (klein, Leerzeichen → «-»). Intermix gehört heute zu Putzmeister. */
    mixers: ['Putzmeister', 'Liebherr', 'Cifa', 'Schwing Stetter', 'Belloli'],
    mixerNotice:
      'Wir sind unabhängig von jedem Hersteller und kein Vertragshändler.',
  },

  /** Elemente, die sich per Schalter abschalten lassen. */
  labels: { kraneNachMass },

  features: {
    /** Heiri Steiner bleibt in der Übergangszeit beratend dabei – alles dazu hängt hier. */
    heiriAdvisory: true,
    /** Belege auf «Krane nach Mass» (content/krantechnik.ts `craneReferences`) – an, sobald Fotos da sind. */
    craneReferences: false,
    /** Abschnitt «Es funktioniert. Mit Garantie.» (home/Guarantees) auf allen Seiten. */
    guarantees: true,
  },

  /** Saison-Hinweise: von/bis als MM-TT, über den Jahreswechsel erlaubt. */
  seasons: [
    {
      id: 'winter-revision',
      from: '11-01',
      to: '02-28',
      text: 'Trommeltausch im Winter: Der Fahrmischer ist im Frühling bereit, wenn die Saison anzieht.',
      href: '/fahrzeugtechnik/trommeltausch#winter',
      label: 'Termin planen',
      pages: ['/', '/fahrzeugtechnik', '/service'], // auf dem Trommeltausch steht der Winter selbst (#winter)
    },
    {
      id: 'heukran-planung',
      from: '01-01',
      to: '04-30',
      text: 'Saison-Check für Ihre Heukrananlage: jetzt planen, damit sie beim ersten Schnitt läuft.',
      href: '/krantechnik/heukrananlagen#saison-check',
      label: 'Saison-Check planen',
      pages: ['/', '/krantechnik', '/krantechnik/heukrananlagen'],
    },
    {
      id: 'heukran-herbst',
      from: '10-01',
      to: '11-30',
      text: 'Saison-Check: Lassen Sie Ihren Heukran jetzt prüfen, damit er beim ersten Schnitt läuft.',
      href: '/krantechnik/heukrananlagen#saison-check',
      label: 'Saison-Check planen',
      pages: ['/', '/krantechnik', '/krantechnik/heukrananlagen'],
    },
  ],

  areas,

  /** Service: Einstieg nach Anliegen und Notfall auf EINER Seite – im Kopf ein einfacher Link. */
  service: {
    label: 'Service',
    href: '/service',
    text: 'Einstieg nach Anliegen – wenn etwas still steht, geprüft oder repariert werden muss.',
    dd: 'Wenn etwas still steht, geprüft oder repariert werden muss.',
    illo: 'menu/service',
    children: [],
  },

  /**
   * Unternehmen – im Kopf als Menü «Unternehmen» (Über uns · Ratgeber · Kontakt · Karriere) mit Bild je
   * Unterpunkt, im Fuss als Spalte. Kontakt ist kein eigener Punkt der Hauptzeile mehr (Entscheid 127):
   * Telefon und «Anfrage stellen» stehen rechts im Kopf – das ist der Weg zu uns.
   * Testnotiz #1154: Ratgeber und Karriere waren vorher nur im Fuss und im
   * Mobil-Menü zu finden. Jede Seite muss über den Kopf erreichbar sein – geprüft beim Bauen
   * (scripts/check-site.mjs, «über das Menü erreichbar»).
   */
  about: {
    id: 'unternehmen',
    label: 'Unternehmen',
    href: '/ueber-uns',
    /** Die Übersichtskachel (ddSelf) heisst wie die Seite, nicht wie der Menüpunkt. */
    selfLabel: 'Über uns',
    overview: 'Mehr über uns',
    text: 'Standort, Team, Geschichte und die Übergabe von HS Steiner.',
    photo: 'werkstatt-aussen',
    dd: 'Seit {{history.founded}} in Tuttwil – aus HS Steiner wird {{brand.name}}.',
    illo: 'menu/ueber',
    /** Die Übersichtskachel heisst «Über uns» (nicht «Alles zu Unternehmen») und trägt den eigenen Satz. */
    ddSelf: true,
    /** Reihenfolge aus Kundensicht (Entscheid 128): erst Vertrauen (Über uns, Ratgeber), dann der Weg zu uns
     *  (Kontakt) – Karriere spricht Bewerbende an, nicht Kunden, und steht darum zuletzt. */
    children: [
      { label: 'Ratgeber', href: '/ratgeber', text: 'Prüfpflicht, Heukran planen, Verschleiss', photo: 'pruefung-hallenkran', dd: 'Kurz erklärt: Prüfpflicht, Heukran planen, Verschleiss.', illo: 'menu/ratgeber' },
      { label: 'Kontakt', href: '/kontakt', text: 'Telefon, Anschrift und Anfrage', photo: 'werkstatt-aussen', dd: '{{people.owner.name}} | {{phone.display}} | {{address.street}}, {{address.zip}} {{address.city}}', illo: 'menu/kontakt' },
      { label: 'Karriere', href: '/karriere', text: 'Arbeiten bei {{brand.name}} in Tuttwil', photo: 'team', dd: 'Arbeiten bei {{brand.name}} in Tuttwil.', illo: 'menu/karriere' },
    ],
  },

  /** Hauptaktion überall: Anfrage. */
  cta: { label: 'Anfrage stellen', href: '/kontakt' },

  footer: {
    claim:
      '{{brand.legalName}} (ehemals {{brand.formerLegalName}}) – Fahrzeugtechnik, Krantechnik und Speziallösungen aus Tuttwil-Wängi TG. Seit {{history.founded}}.',
  },

  /**
   * Konto, Profil und ERP – bestehende Next-Anwendung auf derselben Domain.
   * Die Website führt nur dorthin und zeigt den Anmeldezustand an (scripts/account.ts).
   */
  account: {
    login: { label: 'Anmelden', href: '/login' },
    profile: { label: 'Profil', href: '/konto' },
    logout: { label: 'Abmelden', href: '/abmelden' },
    /**
     * ERP – ein ganz gewöhnlicher Link neben «Über uns» und «Kontakt», sichtbar nur für
     * Personal (Admin, Mitarbeiter). Kein Untermenü (Testnotiz #1106): wer ins ERP geht,
     * wählt dort, was er braucht.
     */
    erp: { label: 'ERP', href: '/erp' },
  },
  /**
   * ►►► Die Pfade des ERP auf derselben Domain – EINE Liste. ◄◄◄ Die Website legt dort keine
   * Datei ab (`scripts/check-site.mjs`, `scripts/merge-hosting.mjs`), auf eine `page` darf sie
   * verlinken (check-site). **Eine `private` Seite trägt `noindex`** (X-Robots-Tag in
   * `firebase.json`, `noindexPages`) und ist in robots.txt **nicht** gesperrt – sonst sähe Google
   * das `noindex` nie (Google: «noindex» nicht mit robots.txt sperren). Gesperrt wird nur, was
   * keine Seite ist (`privatePaths`: `/api/`). Offen bleiben die AGB (öffentlich) und die Bundles
   * des ERP – ohne sie lässt sich keine seiner Seiten darstellen. `/dokument` ist die Seite jedes
   * Dokuments, das hinausgeht (`/dokument?t=…`) – privat je Link, darum `noindex`.
   * @type {{ path: string, page: boolean, private: boolean }[]}
   */
  erpPaths: [
    { path: '/erp', page: true, private: true },
    { path: '/konto', page: true, private: true },
    { path: '/login', page: true, private: true },
    { path: '/abmelden', page: true, private: true },
    { path: '/dokument', page: true, private: true },
    { path: '/agb', page: true, private: false },
    { path: '/datenschutz', page: true, private: false },
    { path: '/impressum', page: true, private: false },
    { path: '/api', page: false, private: true },
    { path: '/_next', page: false, private: false },
    // OpenCV für den Dokumentscanner des ERP (frontend/scripts/vendor-opencv.mjs).
    { path: '/vendor', page: false, private: false },
  ],
  /**
   * Was robots.txt sperrt – die privaten Pfade, die keine Seite sind, als Verzeichnis
   * («/api/»), damit «Disallow» nicht auch «/apiXY» trifft.
   * @type {string[]}
   */
  get privatePaths() {
    return this.erpPaths.filter((p) => p.private && !p.page).map((p) => `${p.path}/`);
  },
  /**
   * Was Google von `/api/` doch lesen muss: aus diesen Antworten entsteht die Seite eines Teils (scripts/parts.ts), seine Bilder
   * stehen in der Liste für Google Shopping. Die genauere Zeile gewinnt gegen «Disallow: /api/».
   */
  get openApi() {
    return ['/api/v1/public/parts', '/api/v1/public/shop/parts/{number}'];
  },
  /**
   * Die privaten Seiten – sie tragen überall `noindex` (`firebase.json`, Wächter
   * `scripts/seo.test.mjs`) und bleiben für Crawler lesbar, damit das `noindex` wirkt.
   * @type {string[]}
   */
  get noindexPages() {
    return this.erpPaths.filter((p) => p.private && p.page).map((p) => p.path);
  },

  seo: {
    /**
     * Stand der Seiteninhalte (JJJJ-MM-TT) – `lastmod` in der Sitemap für jede Seite ohne
     * eigenes Datum. Ratgeber und Rechtstexte tragen ihr eigenes (`updated`). Wer eine Seite
     * inhaltlich überarbeitet, zieht dieses Datum nach.
     */
    contentUpdated: '2026-10-08',
    sameAs: [],
    /**
     * Wo wir im Einsatz sind – als Ländercodes (ISO 3166-1) für JSON-LD `areaServed`; dieselbe
     * Aussage wie `area.summary` («in der Schweiz, in Deutschland und Österreich …»).
     */
    areaServed: ['CH', 'DE', 'AT'],
    /**
     * robots.txt im Modus «live»: diese Crawler ausdrücklich zugelassen – Suchmaschinen (Bing
     * trägt auch Copilot) und KI-Dienste (OpenAI, Anthropic, Perplexity, Google Gemini, Apple,
     * DuckDuckGo, xAI). xAI hat seine Namen nicht selbst veröffentlicht («GrokBot», «xAI-Grok»
     * sind die gebräuchlichen); für jeden anderen gilt ohnehin die Gruppe `User-agent: *`.
     */
    bots: [
      'Googlebot', 'Bingbot', 'Google-Extended', 'GPTBot', 'OAI-SearchBot', 'ChatGPT-User',
      'ClaudeBot', 'Claude-User', 'Claude-SearchBot', 'PerplexityBot', 'Perplexity-User',
      'Applebot', 'Applebot-Extended', 'DuckDuckBot', 'DuckAssistBot', 'GrokBot', 'xAI-Grok', 'CCBot',
    ],
    knowsAbout: [
      'Krane nach Mass', 'Sonderkrane', 'Kranservice', 'INEXXIO 365', 'Kranmodernisierung', 'Heukrananlagen',
      'Brückenkrane', 'Hängekrane', 'Schwenkkrane', 'Bootskrane', 'Mastkrane', 'Bootslifte',
      'Kranprüfung', 'Kranwartung', 'Funkfernsteuerung', 'Frequenzumrichter', 'Fahrmischer', 'Trommeltausch',
      'Verschleissteile für Fahrmischer', 'Spezialmaschinenbau', 'Anbaugeräte für Baumaschinen', 'Baumaschinen',
    ],
  },
}, {
  keep: [
    'brand.name', 'brand.legalName', 'brand.formerLegalName', 'brand.alternateNames', 'people.owner.name', 'people.founder.name',
    'phone', 'email', 'address.street', 'address.zip', 'address.city', 'address.municipality', 'address.canton', 'address.country', 'hours', 'mapsUrl',
    'marks.mixers', 'account.erp', 'erpPaths', 'seo.contentUpdated', 'seo.bots', 'seo.sameAs', 'seo.areaServed',
  ],
});

/**
 * ►►► Die Navigation – EINE Liste für Kopf, Mobil-Menü und Fuss (Testnotiz #1209). ◄◄◄
 * Der Fuss zeigt genau die Punkte des Kopfs, in derselben Reihenfolge – weil er dieselbe
 * Liste liest, nicht weil jemand zwei Listen gleich hält. `scripts/check-site.mjs` prüft es
 * zusätzlich am gebauten HTML.
 * Ein Punkt ohne Unterseiten ist im Kopf ein einfacher Link – Übersichts-Zeile und Bild hat
 * nur, wer ein Untermenü trägt.
 * @typedef {{ id: string, label: string, href: string, overview?: string, text: string, photo?: string, dd: string, illo: string, ddSelf?: boolean, selfLabel?: string, children: SubPage[] }} NavGroup
 * @type {NavGroup[]}
 */
export const navigation = [
  ...site.areas.map(({ id, label, href, overview, text, photo, dd, illo, children }) => ({ id, label, href, overview, text, photo, dd, illo, children })),
  { id: 'service', ...site.service },
  site.about,
];

/**
 * Fehlt diese Angabe?
 * @param {unknown} value
 */
export function isMissing(value) {
  return typeof value !== 'string' || value.trim() === '';
}

/** Die E-Mail-Adresse, die heute funktioniert. */
export function contactEmail() {
  return isMissing(site.email.primary) ? site.email.legacy : site.email.primary;
}

/**
 * Läge diese Datei der Website (Pfad relativ zu dist/, ohne führenden Schrägstrich) auf einem
 * Pfad des ERP? – `erp.html`, `erp/…`, `api/…`, aber nicht `erpel.html`.
 * @param {string} rel
 */
export function onErpPath(rel) {
  return site.erpPaths.some(({ path }) => {
    const name = path.slice(1);
    return rel === name || rel === `${name}.html` || rel.startsWith(`${name}/`);
  });
}

/** Der Bereich zu einer ID – bricht den Build, wenn es ihn nicht gibt. */
export function areaOf(/** @type {string} */ id) {
  const a = site.areas.find((x) => x.id === id);
  if (!a) throw new Error(`Bereich «${id}» gibt es nicht in site.areas.`);
  return a;
}
