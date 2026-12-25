// @ts-check
import { t } from '../i18n/t.mjs';
/**
 * ►►► **Produkte mit Wahl – EINE Liste** (Projektakte docs/konzept/produkte.md, Stufe 1). ◄◄◄
 *
 * Fragen, Optionen und Wörter stehen hier, der **Preis nur im ERP** (Artikel, Kachel «Verkauf»). Die erste Frage wählt
 * das Produkt: ihre Optionen tragen einen `place`, an ihm hängt im ERP die Spanne. Die übrigen Fragen ändern das Bild und
 * gehen mit der Anfrage mit, nie den Betrag. `custom` = nach Mass, darum kein Betrag.
 *
 * `scripts/export-erp.mjs` schreibt daraus `backend/app/assets/website_products.json`: der Server prüft die Wahl gegen
 * dieselben Schlüssel und nennt sie im ERP mit denselben deutschen Wörtern.
 *
 * @typedef {{ id: string, title: string, text: string, place?: string, custom?: boolean }} Option
 * @typedef {{ id: string, short: string, ask: string, help: string, options: Option[] }} Question
 * @typedef {{ src: string, when: Record<string, string>, says: string, asks?: string, at?: string }} Picture
 * @typedef {{ id: string, name: string, title: string, lead: string, caption: string, price: string, near: string, sum?: boolean, pictures: Picture[], questions: Question[] }} Product
 */

/** Die Plätze der Website im ERP: Schlüssel → Wort (nur im ERP zu lesen, darum nicht übersetzt). */
export const places = {
  'heukran-schiene': 'Heukran: Einschienenkran',
  'heukran-bruecke': 'Heukran: Brückenkran',
  'heukran-drehkran': 'Heukran: Drehkran',
  'trommel-bis-7': 'Trommel: bis 7 m³',
  'trommel-7-bis-9': 'Trommel: über 7 bis 9 m³',
  'trommel-ueber-9': 'Trommel: über 9 m³',
};

export const products = t('produkte', {
  /** @type {Product} */
  heukran: {
    id: 'heukran',
    name: 'Heukran',
    title: 'Ihr Heukran',
    lead: 'Ohne Kabine, per Funk: Sie steuern vom Boden, vom Wagen oder vom Heustock aus.',
    caption: 'Die Fotos zeigen gebaute Anlagen. Ihren Kran planen wir nach Mass. Verbindlich ist die Offerte nach der Besichtigung.',
    price: 'Richtpreis mit Montage, inkl. MWST.',
    near: 'Gratis und unverbindlich, in der ganzen Schweiz.',
    /** Echte Anlagen: jede Antwort hat ihr Foto, die Bühne zeigt die zuletzt berührte Frage. */
    pictures: [
      { src: 'heukran-titel', when: {}, says: 'Heukran mit Greifer an der Laufschiene' },
      { src: 'foto/heukran-einsatz', when: { stock: 'ein' }, at: '45% 40%', says: 'Einschienenkran' },
      { src: 'foto/heukran-bruecke', when: { stock: 'mehrere' }, at: '50% 40%', says: 'Brückenkran im Schafstall' },
      { src: 'foto/heukran-drehkran', when: { stock: 'winkel' }, at: '40% 50%', says: 'Drehkran mit Ausleger' },
      { src: 'foto/heukran-greifer', when: { gut: 'heu' }, asks: 'gut', at: '45% 45%', says: 'Greifer mit losem Heu' },
      { src: 'foto/heukran-angepasst', when: { gut: 'ballen' }, at: '50% 75%', says: 'Greifer für Rundballen' },
      { src: 'foto/heukran-katze', when: { gut: 'schwer' }, at: '60% 50%', says: 'Hubwerk und Greifer' },
      { src: 'foto/heukran-funk', when: { bau: 'neu' }, asks: 'bau', at: '50% 40%', says: 'Neue Scheune, bedient per Funk' },
      { src: 'foto/heukran-angepasst', when: { bau: 'steht' }, at: '40% 20%', says: 'Kran im alten Gebälk' },
      { src: 'karten/kran-versatz', when: { bau: 'kurve' }, says: 'Schiene mit Kurve und Absatz' },
    ],
    questions: [
      {
        id: 'stock', short: 'Reichweite', ask: 'Wo soll der Greifer hinkommen?', help: 'Davon hängt ab, welcher Kran zu Ihnen passt.',
        options: [
          { id: 'ein', place: 'heukran-schiene', title: 'Ein langer Heustock', text: 'Der Kran fährt auf einer Schiene dem Heustock entlang.' },
          { id: 'mehrere', place: 'heukran-bruecke', title: 'Mehrere Heustöcke', text: 'Eine Brücke fährt über die ganze Breite der Scheune.' },
          { id: 'winkel', place: 'heukran-drehkran', title: 'Auch verwinkelte Stellen', text: 'Ein drehbarer Ausleger reicht auch in Ecken und Nischen.' },
        ],
      },
      {
        id: 'gut', short: 'Greifgut', ask: 'Was soll er greifen?', help: 'Mehreres? Wählen Sie das Schwerste.',
        options: [
          { id: 'heu', title: 'Loses Heu oder Stroh', text: 'Viel Volumen, wenig Gewicht: Dafür genügt ein leichter Kran.' },
          { id: 'ballen', title: 'Ballen', text: 'Der Greifer packt den ganzen Ballen und setzt ihn ab.' },
          { id: 'schwer', title: 'Silage oder Mist', text: 'Greifer und Kran legen wir für die schwerere Last aus.' },
        ],
      },
      {
        id: 'bau', short: 'Scheune', ask: 'Wie sieht das Gebäude aus?', help: 'Fotos helfen, sind aber nicht nötig.',
        options: [
          { id: 'neu', title: 'Neubau geplant', text: 'Kran und Gebäude stimmen wir von Anfang an aufeinander ab.' },
          { id: 'steht', title: 'Die Scheune steht schon', text: 'Ob sie den Kran trägt, klären wir vor dem Bau.' },
          { id: 'kurve', custom: true, title: 'Mit Kurve oder Steigung', text: 'Die Schiene folgt Ihrem Gebäude, um Kurven und über Absätze.' },
        ],
      },
    ],
  },
  /** @type {Product} */
  trommel: {
    id: 'trommel',
    name: 'Trommeltausch',
    title: 'Ihre neue Trommel',
    lead: 'Neue Trommel, gleicher Fahrmischer: Es lohnt sich, wenn das Fahrgestell noch gut ist.',
    caption: 'Das Bild zeigt das Prinzip. Rot ist, was neu kommt. Verbindlich ist die Offerte nach der Besichtigung.',
    price: 'Richtpreis mit Einbau bei uns, inkl. MWST.',
    near: 'Unverbindlich. Kostet die Anfahrt etwas, sagen wir es vorher.',
    /** EIN Fahrmischer auf derselben Leinwand: er steht still, rot wird, was neu kommt – alles Gewählte zusammen (`sum`). */
    sum: true,
    pictures: [
      { src: 'produkte/trommel-start', when: {}, says: 'Ihr Fahrmischer heute' },
      { src: 'produkte/trommel-trommel', when: { ladung: '*' }, says: 'Neue Trommel, Ihr Fahrgestell' },
      { src: 'produkte/trommel-antrieb', when: { antrieb: 'muede' }, says: 'Dazu Getriebe und Hydraulik' },
      { src: 'produkte/trommel-teile', when: { teile: 'neu' }, says: 'Dazu Trichter, Schurre und Rinnen' },
      { src: 'produkte/trommel-aufbau', when: { antrieb: 'muede', teile: 'neu' }, says: 'Der ganze Aufbau neu' },
    ],
    questions: [
      {
        id: 'ladung', short: 'Ladung', ask: 'Wie viel Beton laden Sie?', help: 'Gemeint ist die Ladung, nicht das Volumen der leeren Trommel.',
        options: [
          { id: 'm7', place: 'trommel-bis-7', title: 'Bis 7 m³', text: 'Typisch für Fahrmischer mit drei Achsen.' },
          { id: 'm9', place: 'trommel-7-bis-9', title: 'Über 7 bis 9 m³', text: 'Typisch für Fahrmischer mit vier Achsen.' },
          { id: 'm10', place: 'trommel-ueber-9', title: 'Über 9 m³', text: 'Typisch für fünf Achsen oder Sattelauflieger.' },
        ],
      },
      {
        id: 'antrieb', short: 'Antrieb', ask: 'Wie läuft der Trommelantrieb heute?', help: 'Gemeint sind Getriebe und Hydraulik der Trommel.',
        options: [
          { id: 'gut', title: 'Läuft gut', text: 'Der Antrieb bleibt. Wir schliessen ihn an und prüfen ihn.' },
          { id: 'muede', title: 'Verliert Öl, ist laut', text: 'Was nötig ist, ersetzen wir gleich beim Trommeltausch.' },
        ],
      },
      {
        id: 'teile', short: 'Trichter und Rinnen', ask: 'Was ist mit Trichter, Schurre und Rinnen?', help: 'Dort reibt der Beton bei jeder Fuhre.',
        options: [
          { id: 'bleiben', title: 'Sind noch gut', text: 'Ihre Teile bleiben am Fahrmischer.' },
          { id: 'neu', title: 'Gleich mit ersetzen', text: 'Alles in einem Termin: Der Fahrmischer steht nur einmal.' },
        ],
      },
    ],
  },
  /** Was für jedes Produkt gleich ist. */
  words: {
    unsure: 'Weiss ich nicht',
    range: 'CHF {low} bis {high}',
    noRange: 'Preis nach der Besichtigung',
    noRangeText: 'Sie erhalten eine verbindliche Offerte und entscheiden dann.',
    custom: 'Hier bauen wir ganz nach Mass. Den Preis nennen wir nach der Besichtigung.',
    button: 'Besichtigung anfragen',
    buttonShort: 'Anfragen',
    form: 'Wir schauen es uns an.',
  },
}, { keep: ['*.name', '*.questions.*.options.*.place', '*.pictures.*.when', '*.pictures.*.at', '*.pictures.*.asks'] });
