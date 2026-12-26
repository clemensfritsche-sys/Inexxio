import type { Query, QueryClient } from '@tanstack/react-query';
import { DETAILS } from './feed';
import { savesOpen } from './open-saves';

/** Diese Bereiche füllen kein Formular – auf sie wartet niemand (der Verlauf lädt Seite um Seite). */
const NO_FORM: readonly unknown[] = ['history', 'talks', 'pins', 'now'];
/** Person und Firma füllen sich aus ihrer Zeile im Feed. */
const ROWS: readonly unknown[] = ['people', 'companies'];

const fillsForm = ({ queryKey: [area, list] }: Query) => (area === 'feed'
  ? ROWS.includes(list)
  : (DETAILS as readonly unknown[]).includes(area) && !NO_FORM.includes(area));

const LOOK_EVERY = 100;

/**
 * ►►► **Sobald die offene Ansicht neue Werte hat und nichts Getipptes mehr offen ist: `then`, einmal.** ◄◄◄
 *
 * Geladen wird hier nichts – das tut die Invalidierung nach dem Schreiben (`lib/use-feed`). Ein zweites
 * `refetchQueries` bräche sie ab und schickte jede Abfrage doppelt. Scheitert ein Abruf, bleibt er «veraltet»: dann
 * beginnt die Ansicht erst nach dem nächsten, der gelingt – nie mit alten Werten. Zurück kommt das Abbrechen.
 */
export function whenFresh(qc: QueryClient, then: () => void): () => void {
  const stale = (q: Query) => q.state.fetchStatus === 'fetching' || (q.state.isInvalidated && q.state.data !== undefined);
  let last: ReturnType<typeof setTimeout> | undefined;
  const timer = setInterval(() => {
    if (savesOpen() || qc.getQueryCache().findAll({ type: 'active', predicate: fillsForm }).some(stale)) return;
    clearInterval(timer);
    // Erst nach dem Zeichnen der eben gekommenen Werte: die Zeile reicht der Feed als Eigenschaft herein.
    last = setTimeout(then, 0);
  }, LOOK_EVERY);
  return () => { clearInterval(timer); clearTimeout(last); };
}
