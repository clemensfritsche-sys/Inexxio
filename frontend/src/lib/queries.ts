'use client';

import { useEffect, useRef, useState } from 'react';
import { hashKey, keepPreviousData, useQuery, type QueryKey } from '@tanstack/react-query';
import { api, type Req } from '@/lib/api';
import type { Detail } from '@/lib/feed';

/**
 * ►►► **Die Schlüssel der Detailansichten – an EINER Stelle gebaut.** ◄◄◄
 *
 * Das erste Glied ist der Bereich aus `lib/feed.DETAILS`; über ihn invalidiert die Tabelle
 * `TOUCHES` nach einem Schreibvorgang (`lib/use-feed.ts`). Die Listen des Feeds stehen unter
 * `feed.feedKey`. **Query-Daten treiben nie ein Formular**: ein Formular mit Auto-Save wird
 * einmal befüllt und hält dann seinen eigenen Zustand.
 */
const key = (area: Detail, ...rest: unknown[]) => [area, ...rest] as const;

export const qk = {
  document: (id: number) => key('document', id),
  documentsOf: (id: number) => key('documentsOf', id),
  /** Ein 3D-Modell: die Datei und was der Server aus ihr liest (gespeichert unter der Nummer). */
  model: (url: string, id?: number) => key('document', id ?? 0, 'model', url),
  /** Ein Video, ganz geholt – die Datei hinter dieser Adresse ändert sich nie. */
  video: (url: string) => key('catalog', 'video', url),
  /** Je Filter (alles, Nachrichten, Dokumente, Änderungen) eine Abfrage – der Server gibt nur, was gezeigt wird. */
  history: (objectId: number, kind: string | null = null) => key('history', objectId, kind),
  /** Unter `history`: eine neue oder zurückgenommene Nachricht lädt auch die Suche neu. */
  messageHits: (q: string) => key('history', 'search', q),
  senders: () => key('senders'),
  mailboxes: (of: number) => key('mailboxes', of),
  /** Übrige Mails eines Postfachs – die Liste (Suche, Spam) und eine geöffnete; beides steht nur in Gmail. */
  rest: (channel: string, spam: boolean, q: string) => key('rest', channel, spam, q),
  restMail: (channel: string, id: string) => key('rest', channel, 'mail', id),
  newsletter: (person: number) => key('newsletter', person),
  /** Der Zugang einer Person am Datensatz: Passkeys, Verbindungen mit Claude (`person-access`). */
  access: (person: number, what: 'passkeys' | 'mcp') => key('access', person, what),
  company: (id: number) => key('company', id),
  /** Neubau E2: eine Vorlage (mit Fassungen und Schloss), ein Auftrag. */
  template: (id: number) => key('template', id),
  order: (id: number) => key('order', id),
  /** Neubau E8: ein Artikel (mit Fassungen, Zustand je Fassung, Schloss). */
  article: (id: number) => key('article', id),
  /** Der Verkauf: Platz und Spanne auf der Website. */
  piecePlates: (id: number) => key('piece', id, 'plates'),
  articleSale: (id: number) => key('article', id, 'sale'),
  /** Die Merkmale, die Artikel schon tragen – Vorschläge beim Tippen. */
  articleTags: (q: string) => key('article', 'tags', q),
  /** Neubau E9: der Bestand am Artikel (unter dem Artikel, lädt mit ihm nach), ein Stück, die Stücke eines Auftrags. */
  stock: (article: number) => key('article', article, 'stock'),
  /** Die offenen Ware-Zeilen eines Lieferanten für den Eingang – unter dem Artikel, ein Eingang lädt sie nach. */
  openLines: (article: number, party: number | null) => key('article', article, 'lines', party),
  piece: (id: number) => key('piece', id),
  /** Der Rückruf an einem Stück oder Artikel – unter den Stücken, was sie ändert, lädt ihn nach. */
  recalls: (id: number) => key('piece', id, 'recalls'),
  /** Die Aufträge einer Person oder Firma – im Bereich «order»: jedes Schreiben an einem Auftrag lädt sie nach. */
  partyOrders: (id: number) => key('order', 'party', id),
  /** Die Anfrage der Website, aus der ein Auftrag entsteht. */
  inquiry: (message: number) => key('order', 'inquiry', message),
  orderPieces: (order: number) => key('order', order, 'pieces'),
  /** Der Ablauf eines Auftrags (E10a): Schritte, wer dran ist, Protokoll, Stunden. */
  orderSteps: (order: number) => key('order', order, 'steps'),
  /** Der Schluss eines Auftrags (E13): je Stück, Papiere, Befunde. */
  orderShipping: (order: number) => key('order', order, 'shipping'),
  shop: () => key('company', 'shop'),
  orderFinish: (order: number) => key('order', order, 'finish'),
  /** Termine je Schritt, Kosten (E14) – unter dem Auftrag. */
  orderDates: (order: number) => key('order', order, 'dates'),
  orderCosts: (order: number) => key('order', order, 'costs'),
  /** Die Wiederholung bzw. der Mietvertrag (E15) – unter dem Auftrag. */
  orderLoop: (order: number) => key('order', order, 'loop'),
  /** Was am Artikel fehlt und unterwegs ist (E15). */
  supply: (article: number) => key('article', article, 'supply'),
  /** Die Woche (E14) – unter «Jetzt»; ohne Tag die laufende. */
  week: (day: string | null) => key('now', 'week', day),
  /** Die Fristen an einem Ding (E14) – sie kommen aus seinen Dokumenten und laden mit ihnen nach. */
  deadlines: (id: number) => key('documentsOf', id, 'deadlines'),
  nextCheck: (piece: number) => key('piece', piece, 'next-check'),
  inside: (piece: number) => key('piece', piece, 'inside'),
  asset: (piece: number) => key('piece', piece, 'asset'),
  conformity: (piece: number) => key('piece', piece, 'conformity'),
  /** Die Stunden des Jahres und das Verzeichnis der Anlagen einer Gesellschaft (E14, nur Admin). */
  companyResult: (company: number, year: number) => key('company', company, 'result', year),
  companyAssets: (company: number, day: string | null) => key('company', company, 'assets', day),
  /** Die MWST eines Quartals (nur Admin); ohne Quartal das älteste, das noch einzureichen ist, sonst das laufende. */
  companyVat: (company: number, quarter: string | null) => key('company', company, 'vat', quarter),
  /** Bilanz und Gewinn, ein Konto in einem Monat (Buchhaltung 3, nur Admin). */
  companyLedger: (company: number, month: string | null) => key('company', company, 'ledger', month),
  ledgerSheet: (company: number, account: number, month: string) => key('company', company, 'ledger', month, account),
  /** Der Jahresabschluss (Buchhaltung 4, nur Admin); ohne Jahr das älteste, das noch nicht genehmigt ist. */
  yearEnd: (company: number, year: number | null) => key('company', company, 'year-end', year),
  /** Die Bankkonten und ihre Zeilen je Monat (Buchhaltung 2a, nur Admin). */
  companyBank: (company: number) => key('company', company, 'bank'),
  bankChoices: (company: number, line: number) => key('company', company, 'bank', 'line', line),
  bankLines: (company: number, account: number, month: string) => key('company', company, 'bank', account, month),
  /** Alle Konten bei Anbietern (U117, nur Admin) – am Anbieter und an der eigenen Gesellschaft dieselbe Liste. */
  logins: () => key('company', 'logins'),
  /** Nachweise und wer die KE unterschreibt (E13) – unter der Gesellschaft. */
  companyFinish: (company: number) => key('company', company, 'finish'),
  claims: (company: number, year: number) => key('company', company, 'claims', year),
  /** Stunden einer Person je Auftrag in einem Monat (E10a, aus «Nehmen» abgeleitet). */
  timeOrders: (person: number, period: string) => key('time', person, 'orders', period),
  /** Der Abschnitt «Geld» eines Auftrags – unter dem Auftrag, lädt mit ihm nach. */
  orderMoney: (id: number) => key('order', id, 'money'),
  /** «Rechnung ersetzen»: beide Anschriften, je Rechnung und Wahl Firma oder privat. */
  replacing: (id: number, invoice: string, business: boolean | null) => key('order', id, 'money', 'replacing', invoice, business),
  /** «Bücher abgeschlossen bis» einer eigenen Gesellschaft. */
  period: (company: number) => key('company', company, 'period'),
  /** Die offenen Posten einer eigenen Gesellschaft (E3, seitenweise) – unter der Gesellschaft. */
  openItems: (company: number) => key('company', company, 'open-items'),
  /** Die Ausgaben einer eigenen Gesellschaft je Kostenart und ihre offenen Lieferantenrechnungen (E6-1). */
  expenses: (company: number) => key('company', company, 'expenses'),
  payables: (company: number) => key('company', company, 'payables'),
  /** Die Kurse fremder Währungen (E5b-1) – an der Betreiber-Gesellschaft, darum unter «company». */
  rates: () => key('company', 'rates'),
  /** Das Angeheftete eines Datensatzes (offene Handgriffe, Wissen). */
  pins: (objectId: number) => key('pins', objectId),
  /** Meine Gespräche (die offenen: die Zahl am «+»). */
  talks: () => key('talks', 'mine'),
  /** Ein Gespräch. */
  talk: (id: number) => key('talks', id),
  /** Die Zeiterfassung einer Person (ein Monat) und einer Gesellschaft (Feiertage, Regeln). */
  time: (person: number, month?: string) => key('time', person, month ?? null),
  companyTime: (company: number, year: number) => key('time', 'company', company, year),
  /** Lohn: die Personalangaben einer Person (`me` = die eigenen im Konto), die Sätze einer Gesellschaft. */
  pay: (person: number | 'me') => key('pay', person),
  payRates: (company: number) => key('pay', 'rates', company),
  /** Lohnlauf eines Monats, Lohnzahlungen einer Gesellschaft, Abrechnungen einer Person (`me` im Konto). */
  payRun: (company: number, month: string) => key('pay', 'run', company, month),
  payPayments: (company: number) => key('pay', 'payments', company),
  paySlips: (person: number | 'me') => key('pay', 'slips', person),
  /** Das Jahresende: Lohnausweis einer Person, Jahresliste (`ahv` · `suva` · `pk`) einer Gesellschaft. */
  payCertificate: (person: number, company: string, year: string) => key('pay', 'certificate', person, company, year),
  payYear: (company: number, year: string, kind: string) => key('pay', 'year', company, year, kind),
  /** Die Website-Statistik eines Zeitraums (Tage) – Reiter «Website» am Betreiber. */
  siteStats: (days: number) => key('siteStats', days),
  /** Die aussortierten Anfragen einer Gesellschaft (Spam der Website, `services/spam`). */
  held: (company: number) => key('held', company),
  /** Was sich selten ändert: der Name hinter einer Nummer im Referenzfeld. */
  catalog: (what: string, ...rest: unknown[]) => key('catalog', what, ...rest),
};

/** Die Dokumente an einem Datensatz – Kacheln, Rechtstexte. */
export function useDocumentsOf(objectId: number | null | undefined) {
  return useQuery({
    queryKey: qk.documentsOf(objectId ?? 0),
    queryFn: ({ signal }) => api.documentsOf(objectId!, { signal }),
    enabled: !!objectId,
    meta: { what: 'Dokumente' },
  });
}

/** Wie lange eine Eingabe ruhen muss, bevor eine Prüfung oder Vorschau fragt. */
const SETTLE_MS = 250;

/** Der Wert, nachdem er `ms` lang gleich geblieben ist (verglichen wie ein Query-Schlüssel). */
function useSettled<T>(value: T, ms = SETTLE_MS): T {
  const [settled, setSettled] = useState(value);
  const latest = useRef(value);
  latest.current = value;
  const hash = hashKey([value]);
  useEffect(() => {
    const t = setTimeout(() => setSettled(latest.current), ms);
    return () => clearTimeout(t);
  }, [hash, ms]);
  return settled;
}

/**
 * ►►► **Prüfen und Vorschau – eine Form für alle** (Zeiterfassung, Kündigung). ◄◄◄
 *
 * Die Eingabe wird entprellt (`SETTLE_MS`) und ist Teil des Schlüssels: eine Antwort auf eine
 * ältere Eingabe kann die neuere nie überschreiben, eine überholte Anfrage bricht ab
 * (`signal`). Bis die neue Antwort da ist, bleibt die alte stehen (`keepPreviousData`) – die
 * Fläche springt nicht. `input === null` heisst: nichts zu fragen.
 */
export function useDebouncedQuery<I, R>({ name, input, ask, what }: {
  /** Wofür (erstes Glied des Schlüssels) – nie invalidiert: die Antwort hängt an der Eingabe. */
  name: string;
  input: I | null;
  ask: (input: I, req: Req) => Promise<R>;
  what: string;
}) {
  const settled = useSettled(input);
  const queryKey: QueryKey = ['check', name, settled];
  return useQuery({
    queryKey,
    queryFn: ({ signal }) => ask(settled as I, { signal }),
    enabled: settled !== null,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    meta: { what },
  });
}
