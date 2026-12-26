/**
 * ►►► **Ein neuer Eintrag, der von selbst entsteht – genau einmal, und nie verloren.** ◄◄◄
 *
 * Der Auto-Save (`lib/saver.ts`) ändert, was es schon gibt; hier **entsteht** etwas (eine Anschrift im
 * Adressbuch). Darum eigene Regeln:
 *
 * - **Erst, wenn er vollständig ist** (`ready`), nach einer kurzen Pause – `flush` schickt ihn sofort
 *   (Verlassen der Seite, Wechsel des Datensatzes, ein Treffer der Suche).
 * - **Genau einmal**: läuft das Anlegen, legt nichts ein zweites an. Was währenddessen getippt wurde,
 *   geht danach als Änderung an denselben Eintrag.
 * - **Ein Fehler lässt ihn offen** – `flush` oder die nächste Eingabe versucht es wieder.
 * - **`discard`** («Abbrechen») ist der einzige Weg, ihn fallen zu lassen.
 *
 * Ohne React, getestet in `scripts/new-entry.test.mjs`.
 */
export interface NewEntry<T> {
  change(value: T, ready: boolean): void;
  flush(): Promise<void>;
  discard(): void;
  /** Etwas ist getippt und noch nicht angelegt (auch, wenn es noch nicht vollständig ist). */
  pending(): boolean;
  /** Vollständig, aber nicht angelegt – nach `flush` heisst das: abgewiesen. */
  failed(): boolean;
}

export function createNewEntry<T>(opts: {
  delay: number;
  /** Anlegen – gibt die Nummer des Eintrags zurück (für das Nachgereichte), sonst `null`. */
  add: (value: T) => Promise<number | null>;
  update: (id: number, value: T) => Promise<unknown>;
  onDone: () => void;
  onError: (e: unknown) => void;
}): NewEntry<T> {
  let now: { value: T; ready: boolean } | null = null;
  let state: 'open' | 'sending' | 'gone' = 'open';
  let timer: ReturnType<typeof setTimeout> | null = null;
  const stop = () => { if (timer) { clearTimeout(timer); timer = null; } };

  async function flush(): Promise<void> {
    stop();
    if (state !== 'open' || !now?.ready) return;
    state = 'sending';
    let sent = now;
    let id: number | null;
    try {
      id = await opts.add(sent.value);
    } catch (e) {
      state = 'open';
      opts.onError(e);
      return;
    }
    state = 'gone';
    try {
      while (id != null && now !== sent && now.ready) {
        sent = now;
        await opts.update(id, sent.value);
      }
    } catch (e) {
      opts.onError(e);
    }
    opts.onDone();
  }

  return {
    change(value, ready) {
      now = { value, ready };
      stop();
      if (state === 'open' && ready) timer = setTimeout(() => { void flush(); }, opts.delay);
    },
    flush,
    discard() { stop(); if (state === 'open') state = 'gone'; },
    pending: () => state === 'sending' || (state === 'open' && now !== null),
    failed: () => state === 'open' && !!now?.ready,
  };
}
