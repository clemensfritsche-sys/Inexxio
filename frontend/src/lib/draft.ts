/**
 * ►►► **Der Entwurf im «+»** – was in der Eingabe steht, bis es gesendet ist. ◄◄◄
 *
 * Wie bei Claude: schliesst man das «+», steht der Text beim nächsten Öffnen noch da. Er gehört
 * nur diesem Browser (eine Bequemlichkeit, kein Datensatz – vor dem Senden gibt es nichts am
 * Server). Beim Diktieren kommt jeder feste Satz gleich hinein: fällt der Browser aus, steht er noch da. Ohne
 * Speicher im Browser (privat, blockiert) geht nur das Behalten verloren, sonst nichts.
 */

export interface Draft { text: string; place: string }

const KEY = 'inexxio.capture.draft';
export const EMPTY_DRAFT: Draft = { text: '', place: '' };

export function loadDraft(): Draft {
  try {
    const d = JSON.parse(localStorage.getItem(KEY) || 'null') as Partial<Draft> | null;
    return {
      text: typeof d?.text === 'string' ? d.text : '',
      place: typeof d?.place === 'string' ? d.place : '',
    };
  } catch { return EMPTY_DRAFT; }   // kein Speicher im Browser: ein leerer Entwurf
}

export function saveDraft(d: Draft): void {
  try {
    if (!d.text && !d.place) localStorage.removeItem(KEY);
    else localStorage.setItem(KEY, JSON.stringify(d));
  } catch { /* kein Speicher im Browser: der Entwurf lebt nur, solange das «+» offen ist */ }
}
