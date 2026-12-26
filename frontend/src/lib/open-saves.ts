/**
 * ►►► **Was auf dieser Seite noch nicht gespeichert ist** – jeder Auto-Save meldet sich hier an. ◄◄◄
 *
 * Gebraucht, wo eine andere Handlung denselben Datensatz ändert (ein übernommener Vorschlag): vorher geht das
 * Getippte hinaus (`flushOpen`), und die Ansicht beginnt erst neu, wenn nichts mehr offen ist (`savesOpen`) – sonst
 * ginge Getipptes verloren oder ein altes Formular schriebe über den neuen Stand. Ohne React.
 */
export interface OpenSave {
  flush(): Promise<void>;
  /** Getippt oder unterwegs. */
  pending(): boolean;
  /** Vom Server abgewiesen und noch nicht berichtigt. */
  failed(): boolean;
}

const open = new Set<OpenSave>();

/** Anmelden; zurück kommt das Abmelden (für `useEffect`). */
export function track(s: OpenSave): () => void {
  open.add(s);
  return () => { open.delete(s); };
}

export const savesOpen = (): boolean => [...open].some((s) => s.pending() || s.failed());

/** **Alles Getippte jetzt speichern** – scheitert eines, scheitert auch das, was darauf aufbauen wollte. */
export async function flushOpen(): Promise<void> {
  await Promise.all([...open].map((s) => s.flush()));
  if ([...open].some((s) => s.failed())) {
    throw new Error('Eine Änderung auf dieser Seite ist nicht gespeichert. Bitte zuerst berichtigen, dann noch einmal.');
  }
}

/** Solange `fn` läuft, beginnt keine Ansicht neu – ihre Meldung stünde sonst nirgends mehr. */
export async function whileOpen<T>(fn: () => Promise<T>): Promise<T> {
  const done = track({ flush: async () => {}, pending: () => true, failed: () => false });
  try { return await fn(); } finally { done(); }
}

/**
 * **Ein Formular schickt nur, was sich geändert hat** – verglichen mit dem, was der Server zuletzt hatte. Schickte es alle
 * Felder, schriebe eine neue Telefonnummer den Namen zurück, den inzwischen ein Vorschlag oder jemand anderes geändert hat.
 */
export function changesSince<T extends object>(first: T) {
  let had = first;
  return async (now: T, send: (changed: Partial<T>) => Promise<unknown>): Promise<void> => {
    const diff = Object.fromEntries(Object.entries(now)
      .filter(([k, v]) => !Object.is(v, had[k as keyof T]))) as Partial<T>;
    if (!Object.keys(diff).length) return;
    await send(diff);
    had = now;
  };
}
