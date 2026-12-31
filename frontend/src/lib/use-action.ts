'use client';

import { useCallback, useState } from 'react';
import { ApiError } from '@/lib/api';

/** Wie viele eigene Handlungen gerade auf ihre Antwort warten. */
let live = 0;

/** **Läuft gerade eine eigene Handlung?** – was sich inzwischen am Datensatz ändert, kann ihre Wirkung sein. */
export const acting = (): boolean => live > 0;

/**
 * ►►► **Eine Handlung am Server – läuft, scheitert oder gelingt. EIN Baustein dafür.** ◄◄◄
 *
 * `run(fn)` setzt `busy`, leert den Fehler, wartet auf `fn` und gibt ihr Ergebnis zurück. Scheitert
 * sie, steht der Satz des Servers in `error`, `onError` sieht den Fehler selbst, und `run` gibt
 * `undefined`. `busy` sperrt Handlungen, nie Felder (Hausregel). Was die Antwort bewirkt (in den
 * Cache legen, weiter navigieren), macht der Aufrufer – der Baustein kennt nur den Ablauf.
 * `fallback` ist der Satz, wenn der Fehler keinen eigenen hat.
 *
 * **Jede Handlung am Server läuft hierüber** – ein eigenes `[busy, setBusy]` neben einem
 * `api.…`-Aufruf weist `scripts/action.test.mjs` ab.
 */
export function useAction(fallback?: string) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = useCallback(async <T,>(fn: () => Promise<T>,
                                    onError?: (e: unknown) => void): Promise<T | undefined> => {
    live += 1;
    setBusy(true);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(errorText(e, fallback));
      onError?.(e);
      return undefined;
    } finally {
      live -= 1;
      setBusy(false);
    }
  }, [fallback]);
  return { busy, error, setError, run };
}

/** **Der Satz eines Fehlers** – die Meldung des Servers, sonst `fallback`, sonst der Wert selbst. */
export function errorText(e: unknown, fallback?: string): string {
  if (e instanceof Error) return e.message;
  return fallback ?? String(e);
}

/** Eine Abweisung des Servers und ihr Feld – sie steht dort, nicht oben. */
export type Refusal = { field: string | null; msg: string } | null;

/** **Das Feld, an dem der Server abweist** – `null`, wenn er keines nennt (oder gar nicht antwortete). */
export const fieldOf = (e: unknown): string | null => (e instanceof ApiError ? e.field ?? null : null);

/** **Je Feld sein Satz** (422) – nennt der Server nur eines, steht dort die Meldung. */
export const fieldsOf = (e: unknown): Record<string, string> =>
  (e instanceof ApiError ? e.fields ?? (e.field ? { [e.field]: e.message } : {}) : {});

/** **Eine Abweisung: Feld und Satz** – die EINE Stelle für «der Satz gehört ans Feld». */
export const refusalOf = (e: unknown, fallback: string): Refusal =>
  ({ field: fieldOf(e), msg: errorText(e, fallback) });

/** Das Feld der Rückfrage «vielleicht schon erfasst» (`twin_question` der Dienste) – beantwortet mit «Trotzdem …». */
export const ASKED = 'sure';
