/**
 * **Die Seite geht zu – was offen ist, geht noch hinaus** (`pagehide`: Reiter zu, Neuladen, anderer Link).
 * `onLeaving` meldet den Augenblick (Auto-Save, neue Anschrift); `outlives` fragt `lib/api`, damit der
 * Browser eine Anfrage aus diesem Augenblick zu Ende schickt (`keepalive`), statt sie mit der Seite zu verwerfen.
 */
let leaving = false;
if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
  window.addEventListener('pagehide', () => { leaving = true; }, true);
  window.addEventListener('pageshow', () => { leaving = false; }, true);
}

/** So viel darf eine Anfrage mit `keepalive` höchstens tragen (Vorgabe der Browser: 64 KB zusammen). */
const KEEPALIVE_MAX = 60_000;

/** Soll diese Anfrage die Seite überleben? Nur schreibend, nur im Augenblick des Verlassens, nur klein. */
export function outlives(method: string, body: unknown): boolean {
  return leaving && method !== 'GET' && (body == null || (typeof body === 'string' && body.length < KEEPALIVE_MAX));
}

export function onLeaving(run: () => void): () => void {
  if (typeof window === 'undefined' || typeof window.addEventListener !== 'function') return () => {};
  window.addEventListener('pagehide', run);
  return () => window.removeEventListener('pagehide', run);
}
