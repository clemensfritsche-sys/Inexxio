/**
 * ►►► **Was das ERP von React Query hält – und was ein Schreibvorgang daran ändert.** ◄◄◄
 *
 * Der Feed (`app/(erp)/erp/page.tsx`) hält jede Liste unter `['feed', <Liste>]` (Dokumente
 * dazu mit der Suche, seitenweise), die Detailansichten ihre Daten unter `[<Bereich>, …]`
 * (`lib/queries.ts` baut die Schlüssel). `lib/api.ts` meldet jede erfolgreiche Anfrage, die
 * kein GET ist, mit ihrem Pfad (`DATA_CHANGED`); `lib/use-feed.ts` invalidiert dann genau
 * die Bereiche, die `touchedBy` nennt – die EINE Stelle der Invalidierung.
 *
 * Kennt die Tabelle einen Pfad nicht, sind es **alle** Bereiche – ein neuer Endpunkt lässt
 * nichts stehen, er lädt nur mehr als nötig. Eine leere Liste ist eine Aussage: dieser Aufruf
 * ändert nichts (eine Prüfung, eine Vorschau, ein Lesen der KI).
 *
 * Ohne Imports, damit `scripts/feed.test.mjs` die Tabelle gegen die echte Quelle prüft.
 */

/** Das Ereignis, mit dem `lib/api.ts` einen Schreibvorgang meldet (`detail.path`). */
export const DATA_CHANGED = 'inexxio:data-changed';
/** Neue oder verschickte Nachrichten (Abgleich, Senden) – Verlauf, «zu tun», Personen. */
export const MESSAGES_CHANGED = 'inexxio:messages';
/** **Ein Vorschlag ist übernommen** (`detail.objectId` = der Datensatz, an dem er stand) – dessen Ansicht beginnt neu, sobald
 *  sie die neuen Werte hat (`lib/detail-fresh`): ihr Formular füllt sich nur einmal (Auto-Save), die neuen Werte sähe man sonst erst nach dem
 *  Neuladen der Seite (Testlauf 29.11.2026, B13). */
export const HANDGRIFF_TAKEN = 'inexxio:handgriff-taken';

const FEED_LISTS = ['people', 'companies', 'documents', 'todo', 'templates', 'orders', 'articles', 'pieces'] as const;
type FeedList = (typeof FEED_LISTS)[number];

/** Die Bereiche der Detailansichten – je einer ist das erste Glied ihrer Schlüssel. */
export const DETAILS = ['document', 'documentsOf', 'history', 'senders', 'mailboxes', 'rest',
  'newsletter', 'access', 'company', 'pins', 'talks', 'time', 'catalog', 'siteStats',
  'held', 'pay', 'template', 'order', 'article', 'piece', 'now'] as const;
export type Detail = (typeof DETAILS)[number];
type Area = FeedList | Detail;
const AREAS: readonly Area[] = [...FEED_LISTS, ...DETAILS];

/** Der Schlüssel einer Liste – zugleich das Präfix, über das sie invalidiert wird. */
export const feedKey = (list: FeedList) => ['feed', list] as const;

/** Das Präfix eines Bereichs: eine Liste des Feeds oder ein Bereich der Detailansichten. */
export function areaKey(area: Area): readonly string[] {
  return (FEED_LISTS as readonly string[]).includes(area) ? ['feed', area] : [area];
}

/** Alle Pfade der API beginnen hier; die Tabelle nennt, was danach kommt. */
const API = '/api/v1';

/**
 * Pfad (hinter `API`) → betroffene Bereiche; **der erste passende Eintrag gilt**, also das
 * Genauere zuerst. **Jede Änderung steht im Log** – darum lädt jeder Schreibvorgang auch
 * den Verlauf (`history`) nach. `=` am Anfang heisst «genau dieser Pfad», sonst ist es ein Präfix ganzer
 * Pfadteile (`erp/records` trifft `erp/records/…`, nicht `erp/recordsx`). `*` steht für genau einen
 * Pfadteil (eine Nummer).
 */
/**
 * **Was jede Änderung am Datensatz mitnimmt**: den Verlauf (jede Änderung steht im Log) und das
 * Angeheftete – ob sich im Umfeld etwas änderte, leitet der Server aus dem Log ab.
 */
const LOGGED: readonly Area[] = ['history', 'pins'];

const TOUCHES: ReadonlyArray<readonly [string, readonly Area[]]> = [
  // Prüfen, Vorschau, Lesen und Verfassen der KI legen nichts an.
  ['=erp/documents/read', []],
  ['=erp/documents/compose', []],
  ['=erp/documents/model', []],
  // Übersetzungen eines Teils: ein Vorschlag, gespeichert wird nichts.
  ['=erp/articles/*/sale/suggestion', []],
  // Eine Kündigung prüfen (Lohn 3) speichert nichts.
  ['=erp/records/*/staff-facts/notice/preview', []],
  // Die Vorschau einer Mail, Rechnung, Offerte, Anzahlungs- oder Teilrechnung, Gutschrift, Mahnung
  // oder eines Storno zieht keine Nummer
  // und speichert nichts.
  ['=erp/messages/preview', []],
  // Die Vorschau einer Lieferantenrechnung (E6-1) bucht nichts.
  ['=erp/orders/*/money/bills/preview', []],
  ['=erp/companies/*/money/bills/preview', []],
  ['=erp/orders/*/invoice/preview', []],
  ['=erp/orders/*/money/offer/preview', []],
  ['=erp/orders/*/money/deposit/preview', []],
  ['=erp/orders/*/money/partial/preview', []],
  ['=erp/orders/*/money/credit/preview', []],
  ['=erp/orders/*/money/cancel/preview', []],
  ['=erp/orders/*/money/replace/preview', []],
  ['=erp/orders/*/money/reminder/preview', []],
  ['=auth/me/email-check', []],
  ['auth/passkeys', []],
  ['public', []],
  // Ein Dokument, das ein Feld setzt, kann die AGB einer Gesellschaft sein: der Knopf «Vorlage vom …
  // übernehmen» (`legal_updates`) steht an ihrem Datensatz.
  ...(['=erp/documents', '=erp/documents/template', '=erp/documents/*/field'] as const).map((rule) =>
    [rule, ['companies', 'company', 'documents', 'todo', 'document', 'documentsOf', 'pay', 'order', ...LOGGED]] as const),
  // Ein Dokument im Feld des Lohns (Spesenquittung, Anmeldung EO/Suva) bzw. des Geldes (Zahlungsbefehl im
  // Feld «Betreibung») ändert dessen Ansicht; eine Lieferantenrechnung wartet an der Gesellschaft auf «Buchen».
  ['erp/documents', ['company', 'documents', 'todo', 'document', 'documentsOf', 'pay', 'order', ...LOGGED]],
  ['erp/attachments', ['documents', 'todo', 'document', 'documentsOf', ...LOGGED]],
  // Eine Person kann dabei eine Firma anlegen (`sites.resolve`); fehlende Angaben zählen.
  // Der Zugang einer Person (Passkeys zählen in der Liste der Personen).
  ['erp/records/*/passkeys', ['people', 'access', ...LOGGED]],
  ['erp/records/*/mcp', ['access', ...LOGGED]],
  ['erp/records/*/sign-out', ['access', ...LOGGED]],
  // Lohn: eine Personalangabe ändert, was fehlt (zu tun) und was der Arbeitsvertrag weiss;
  // die Sätze rechnen das Pensum der Verträge neu.
  ['erp/records/*/staff-facts', ['pay', 'todo', ...LOGGED]],
  ['=auth/me/staff-facts', ['pay', 'todo', ...LOGGED]],
  // Der Lohnlauf legt Papiere als Dokumente an (Lohnabrechnung, Zahlungsdatei, QST-Abrechnung);
  // eine Zeile von Hand ändert die Vorschau des Laufs.
  ['erp/pay', ['pay', 'time', 'todo', 'documents', 'document', 'documentsOf', ...LOGGED]],
  ['erp/records/*/pay', ['pay', 'todo', ...LOGGED]],
  ['erp/records', ['people', 'companies', 'todo', ...LOGGED]],
  ['auth/me', ['people', 'companies', 'todo', ...LOGGED]],
  ['erp/newsletter', ['people', 'todo', 'newsletter', ...LOGGED]],
  // Eine übrige Mail holen legt eine Nachricht an (und oft eine Person); über einen Absender entscheiden ändert nur, was
  // künftig kommt.
  ['erp/messages/mailboxes/*/rest', ['rest', 'people', 'todo', ...LOGGED]],
  ['erp/messages/mailboxes/*/senders', ['rest']],
  // «Gehört nicht ins ERP»: die Mail steht danach wieder unter «Übrige Mails».
  ['=erp/messages/*/dismiss', ['rest', 'people', 'todo', ...LOGGED]],
  // Ein Postfach verbinden oder trennen setzt die Kontakt-E-Mail der Gesellschaft.
  ['erp/messages/mailboxes', ['companies', 'company', 'mailboxes', 'senders', 'rest', 'todo', ...LOGGED]],
  // Ein unbekannter Absender wird Person; eine Nachricht von uns schliesst Offenes.
  // «Kein Spam» legt Person und Nachricht an, «Spam» nimmt eine Aufgabe weg.
  ['erp/inquiries', ['held', 'people', 'todo', ...LOGGED]],
  // «Freigeben und senden» stellt mit der Mail die Rechnung eines Auftrags (ein Dokument daran).
  ['erp/messages', ['people', 'todo', 'talks', 'order', 'documents', 'documentsOf', ...LOGGED]],
  ['erp/time', ['todo', 'time', 'pay', 'order', 'now', ...LOGGED]],
  // E10a: Nehmen und Loslassen ändern «Jetzt», wer am Schritt dran ist und die Stunden am Auftrag.
  ['erp/tasks', ['todo', 'now', 'order', 'time']],
  // Neubau E2: eine Vorlage (Name, Fassung) steht auch an ihren Aufträgen; ein Auftrag nur an sich.
  // E11: eine Fassung wartet auf die zweite Person (Aufgabe) – «Bestätigen» nimmt sie weg.
  ['erp/templates', ['templates', 'orders', 'template', 'order', 'todo', 'document', 'documentsOf', ...LOGGED]],
  // Neubau E8: Prüfen speichert nichts; eine Fassung kann einen neuen Artikel anlegen (R20), «STEP holen» ein
  // Dokument am Artikel.
  ['erp/articles/*/check', []],
  // Neubau E9: Stücke entstehen am Artikel (Bestand, «zu tun» Nachbestellen), ziehen um, werden gesperrt,
  // verschrottet (ein Papier für die zweite Person) und stecken in Aufträgen.
  ['erp/articles/*/pieces', ['article', 'piece', 'pieces', 'order', 'todo', 'documents', 'documentsOf', ...LOGGED]],
  // E14: eine Anlage ändert Buchwert, Verzeichnis und das Jahr der Gesellschaft; eine Frist, an die nicht mehr
  // erinnert wird, nimmt ihre Aufgabe weg.
  ['erp/pieces/*/asset', ['piece', 'pieces', 'company', ...LOGGED]],
  // Die Mappe zur Konformität: ihre Dokumente hängen am Stück, der Schluss des Auftrags liest sie.
  ['erp/pieces/*/conformity', ['piece', 'pieces', 'order', 'todo', 'documents', 'documentsOf', 'document', ...LOGGED]],
  ['erp/deadlines', ['documentsOf', 'todo', 'now', ...LOGGED]],
  // «Kunde informiert» (U137) steht am Gesperrten, an jedem betroffenen Gerät und in der Aufgabe.
  ['erp/recalls', ['piece', 'pieces', 'todo', ...LOGGED]],
  ['erp/pieces', ['article', 'piece', 'pieces', 'order', 'todo', 'documents', 'documentsOf', 'document', ...LOGGED]],
  ['erp/orders/*/pieces', ['article', 'piece', 'pieces', 'order', 'todo', 'now', ...LOGGED]],
  // Neubau E10a: ein Schritt erledigt, «nicht nötig» oder zurückgenommen – der Ablauf, die Aufgaben, «Jetzt».
  // E11: eine Antwort «nicht gut» sperrt das Stück (T4), die zweite Person nimmt die Aufgabe «Prüfen» weg.
  // Eine Wiederholung (E15) legt Aufträge an und ändert, was an den Artikeln fehlt.
  ['erp/orders/*/loop', ['orders', 'order', 'article', 'piece', 'pieces', 'todo', 'now', ...LOGGED]],
  ['erp/articles/*/ordered', ['article', 'order', 'todo', ...LOGGED]],
  ['erp/orders/*/steps', ['order', 'piece', 'pieces', 'article', 'todo', 'now', ...LOGGED]],
  // E11: eine Abweichung ist eine Aufgabe (bestätigen, verrechnen); «Verrechnen» legt eine Position an;
  // eine neue Fassung übernehmen ändert die Schritte des Auftrags.
  ['erp/orders/*/deviations', ['orders', 'order', 'piece', 'pieces', 'todo', 'now', ...LOGGED]],
  // E12: eine Entnahme verrechnen legt eine Position an; entschieden nimmt sie die Aufgabe «Material» weg.
  ['erp/orders/*/uses', ['orders', 'order', 'piece', 'pieces', 'todo', 'now', ...LOGGED]],
  // Der Schluss (E13): Stücke gehen hinaus, Papiere entstehen, Positionen tragen Stücke.
  ['erp/orders/*/finish', ['orders', 'order', 'piece', 'pieces', 'article', 'todo', 'now', 'documents', 'documentsOf', 'document', ...LOGGED]],
  // «Versendet» schliesst die Stücke ab, stellt Lieferschein und Rechnung und schreibt dem Kunden.
  ['erp/orders/*/shipping', ['orders', 'order', 'piece', 'pieces', 'article', 'company', 'todo', 'now', 'documents', 'documentsOf', 'document', ...LOGGED]],
  ['erp/shop', ['company', 'article', 'templates', ...LOGGED]],
  // Ein Konto bei einem Anbieter (U117) steht an ihm und in der Liste der eigenen Gesellschaft (beides `company`).
  ['erp/companies/*/logins', ['company', ...LOGGED]],
  ['erp/companies/*/finish', ['company', 'todo', 'order', ...LOGGED]],
  ['erp/orders/*/proofs', ['order', 'todo', 'now', ...LOGGED]],
  ['erp/orders/*/lines/*/pieces', ['order', 'piece', 'pieces', ...LOGGED]],
  ['erp/orders/*/version', ['orders', 'order', 'todo', 'now', ...LOGGED]],
  // Ein Stück heisst wie sein Artikel (`pieces`); eine Fassung kann auf die zweite Person warten (`todo`).
  ['erp/articles', ['articles', 'article', 'piece', 'pieces', 'todo', 'documents', 'documentsOf', ...LOGGED]],
  // Rechnung stellen legt das Papier als Dokument am Auftrag an.
  ['erp/orders/*/invoice', ['orders', 'order', 'documents', 'documentsOf', 'document', ...LOGGED]],
  // Geld kommt herein (E3): eine Zahlung vor der Rechnung legt eine Quittung an; jede ändert die
  // offenen Posten der Gesellschaft und «zu tun» (fällig). E4: Offerte, Zusage, Anzahlungs- und
  // Teilrechnung legen ihr Papier an und ändern das Schloss des Auftrags (`OrderOut.lock`).
  ['erp/orders/*/money', ['orders', 'order', 'company', 'todo', 'documents', 'documentsOf', 'document', ...LOGGED]],
  // Eine Position gehört zu einem anderen Auftrag: Kosten beider Aufträge und der Einstand ihrer Stücke.
  ['erp/money/vouchers/*/lines', ['orders', 'order', 'piece', 'pieces', ...LOGGED]],
  ['erp/money', ['orders', 'order', 'company', 'todo', 'documents', 'documentsOf', 'document', ...LOGGED]],
  // Ein Auftrag bringt Aufgaben, greift oder erzeugt Stücke und lässt eine Frist ruhen (E14); «gehört zu» ändert auch
  // den anderen Auftrag.
  ['erp/orders', ['orders', 'order', 'piece', 'pieces', 'article', 'documentsOf', 'todo', 'now', ...LOGGED]],
  // Ein Kurs (E5b-1) nimmt die Aufgabe «Kurs eintragen» weg und gibt Papieren in Fremdwährung den Weg frei.
  ['erp/rates', ['company', 'orders', 'order', 'todo', ...LOGGED]],
  // Bücher abschliessen bucht auch die Abschreibung der Anlagen (E14) und schreibt den Monat fest (Buchhaltung 3).
  ['erp/companies/*/periods', ['company', 'piece', 'pieces', ...LOGGED]],
  // Umbuchen, festschreiben.
  ['erp/companies/*/ledger', ['company', 'todo', 'documents', 'documentsOf', 'document', ...LOGGED]],
  // Eine Lieferantenrechnung an der Gesellschaft buchen (E6-1): Ausgaben, Dokument eingefroren, Aufgabe weg.
  ['erp/companies/*/money', ['company', 'todo', 'documents', 'documentsOf', 'document', ...LOGGED]],
  // Eine Bankzeile erklären (Buchhaltung 2b) kann eine Rechnung bezahlen und nimmt die Aufgabe «Bankzeilen» weg; ihr Beleg
  // und der Kaufvertrag des Betriebs sind danach eingefroren.
  ['erp/companies/*/bank', ['company', 'orders', 'order', 'todo', 'documentsOf', 'document', ...LOGGED]],
  // Eine Bankdatei prüfen speichert nichts; übernehmen bucht Zahlungen und legt den Bankauszug ab.
  ['=erp/companies/*/bank-file/preview', []],
  ['erp/companies/*/bank-file', ['company', 'orders', 'order', 'todo', 'documents', 'documentsOf', 'document', ...LOGGED]],
  ['admin', ['companies', 'todo', 'company', 'documentsOf', ...LOGGED]],
  // Phase 5 · Der Assistent: ein Handgriff kann ALLES ändern, was das ERP kann – er lädt
  // alles nach (wie ein unbekannter Pfad). Sagen, Weglegen, eine Datei ändern nur Gespräche,
  // «zu tun», die Vorschläge am Datensatz.
  ['=erp/assistant/handgriffe/*/run', AREAS],
  ['=erp/assistant/handgriffe/*/done', AREAS],
  ['=erp/assistant/files', []],
  ['erp/assistant/pins', ['pins']],
  ['erp/assistant', ['talks', 'todo', 'pins']],
  // Diktieren bringt nur Text ins Feld – gespeichert ist nichts.
  ['erp/dictation', []],
];

/** Trifft die Regel den Pfad? (`=` genau, sonst Präfix ganzer Pfadteile; `*` = ein Pfadteil.) */
function hits(rule: string, bare: string): boolean {
  const exact = rule.startsWith('=');
  const want = (exact ? rule.slice(1) : rule).split('/');
  const have = bare.split('/');
  if (exact ? have.length !== want.length : have.length < want.length) return false;
  return want.every((part, i) => (part === '*' ? !!have[i] : part === have[i]));
}

/** Welche Bereiche ein Schreibvorgang auf `path` ändert (unbekannt → alle). */
export function touchedBy(path: string): readonly Area[] {
  const full = path.split('?')[0];
  if (!full.startsWith(`${API}/`)) return AREAS;
  const bare = full.slice(API.length + 1).replace(/\/$/, '');
  for (const [rule, areas] of TOUCHES) if (hits(rule, bare)) return areas;
  return AREAS;
}

/** So lange muss ein Datensatz offen sein, bevor ein Klick auf seine Zeile ihn wieder schliesst (B22) – ein
 *  Doppelklick oder ein zweiter Klick, während er lädt, schliesst ihn nie. */
export const CLOSE_AFTER_MS = 500;

/** ►► **Ein Klick auf eine Zeile im Feed**: auf die offene, die schon lange genug offen ist, schliesst sie (dann
 *  steht «Jetzt» da); sonst öffnet er. `shown` = der Datensatz steht gerade sichtbar daneben. ◄◄ */
export function rowClick(shown: boolean, openedAt: number, now: number): 'close' | 'open' {
  return shown && now - openedAt >= CLOSE_AFTER_MS ? 'close' : 'open';
}

/** Der Satz an der offenen Zeile. */
export const CLOSE_TIP = 'Nochmals klicken: schliessen';

/** Seitengrösse jeder Liste, die der Server blättert und durchsucht (Dokumente – `search`,
 *  `limit`, `offset`). */
export const FEED_PAGE = 100;

/**
 * **Die nächste Seite einer Liste** – ihr Anfang ist, was schon da ist. Die letzte Seite war
 * nicht voll → es gibt nichts mehr (der Server nennt keine Gesamtzahl). Bug-Form: eine Liste,
 * die einmal fragt und nie nachlädt, verschweigt alles hinter ihrer ersten Seite.
 */
export function nextOffset(last: readonly unknown[], pages: readonly (readonly unknown[])[]): number | undefined {
  return last.length < FEED_PAGE ? undefined : pages.reduce((n, p) => n + p.length, 0);
}

/** ►► **So lange wartet der Feed höchstens auf «Zu tun»**, wenn die Zeilen schon da sind – kommt es später, rückt
 *  es dann erst nach. Platz halten wäre falsch: gibt es nichts zu tun, spränge die Liste nach oben. ◄◄ */
export const TASKS_WAIT_MS = 1000;

/** Steht noch die graue Form da? Auf die Aufgaben wartet nur die Liste, die sie zuoberst zeigt (ohne Suche und Filter). */
export function feedWaits(at: { loading: boolean; tasksPending: boolean; filter: string | null; search: string }): boolean {
  return at.loading || (at.tasksPending && !at.filter && !at.search);
}

/** So viele Datensätze stehen unter «Zu tun», bis man «weitere» öffnet. */
export const TODO_ROWS = 3;

/** Was der Feed über die Aufgaben eines Datensatzes wissen muss (`types.Todo`). */
interface Doable { object_id: number; items: readonly { type?: string | null; mine?: boolean; offered?: boolean }[] }

/**
 * ►►► **Was zuoberst steht** – ohne Suche der **eigene Datensatz** (dort wird gestempelt, Inhaber 23.12.2026; auch im
 * Filter «Person»), darunter ohne Filter **«Zu tun»: jeder Datensatz mit einer Aufgabe**, ob seine Zeile geladen ist oder
 * nicht (ein Stück, ein Auftrag hinter der ersten Seite). ◄◄◄ Die Reihenfolge ist die des Servers (Dringendes zuerst): die
 * eine Aufgabe, dann was ich tun kann, dann was nur der Admin sieht. `todo` = was davon dasteht (höchstens
 * {@link TODO_ROWS}, mit `all` alle), `waiting` = wie viele es sind. Jeder Datensatz steht genau einmal da: was oben
 * steht, fehlt unten.
 */
export function pinnedRows<R extends { type: string; objectId: number | null }, T extends Doable>(
  rows: R[], at: { me: number | null; task: number | null; filter: string | null; search: string; todos: Iterable<T>; all?: boolean },
): { own: R | null; todo: { todo: T; row: R | null }[]; waiting: number; rest: R[] } {
  const own = !at.search && at.me != null && (!at.filter || at.filter === 'user') ? rows.find((r) => r.objectId === at.me) ?? null : null;
  if (at.search || at.filter) return { own, todo: [], waiting: 0, rest: own ? rows.filter((r) => r !== own) : rows };
  const rank = (t: T) => (t.object_id === at.task ? 0 : t.items.some((i) => i.mine || i.offered) ? 1 : 2);
  // `sort` ist stabil: innerhalb eines Rangs bleibt die Reihenfolge des Servers.
  const due = [...at.todos].filter((t) => t.items[0]?.type && t.object_id !== at.me).sort((a, b) => rank(a) - rank(b));
  const loaded = new Map(rows.map((r) => [r.objectId, r]));
  const todo = due.slice(0, at.all ? due.length : TODO_ROWS).map((t) => ({ todo: t, row: loaded.get(t.object_id) ?? null }));
  const up = new Set<R | null>([own, ...todo.map((t) => t.row)]);
  return { own, todo, waiting: due.length, rest: rows.filter((r) => !up.has(r)) };
}
