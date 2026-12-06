import type { Handgriff } from '@/types';

/**
 * ►►► **Eine Notiz aus einem Vorschlag – in die Eingabe der Person.** ◄◄◄
 *
 * «Öffnen» an einem Vorschlag «Notiz schreiben» legt den Text in die Eingabe (`communication/
 * composer`) des Datensatzes, den er betrifft: dort ändert ihn die Person und speichert ihn mit
 * «Speichern» – damit ist der Vorschlag erledigt (`…/done`). Gehalten wird er bis dahin im
 * Browser (`sessionStorage`, übersteht auch den Sprung vom «+» der Website ins ERP); die Eingabe
 * nimmt ihn genau einmal, und nur die des richtigen Datensatzes. Ohne Eingabe (Datensatz ohne
 * Person) bleibt «Ablegen» in «Auf einen Blick».
 */
interface NoteDraft { handgriff: number; object_id: number; subject: string; body: string }

const KEY = 'ix-note-draft';
/** Ein Vorschlag liegt bereit – eine offene Eingabe greift zu. */
export const NOTE_OFFERED = 'inexxio:note-offered';

/** Wenn der Speicher fehlt (privates Fenster), hält ihn die Seite selbst. */
let kept: NoteDraft | null = null;

/** Ein Vorschlag, der eine Notiz schreibt (`POST /erp/messages`, Kanal «note», an niemanden). */
export function noteOf(h: Handgriff): NoteDraft | null {
  const b = (h.body && typeof h.body === 'object' ? h.body : {}) as Record<string, unknown>;
  if (h.method !== 'POST' || h.path !== '/api/v1/erp/messages' || b.channel !== 'note') return null;
  if (Array.isArray(b.to) && b.to.length) return null;
  return { handgriff: h.id, object_id: h.object_id, subject: String(b.subject ?? ''), body: String(b.body ?? '') };
}

export function offerNote(n: NoteDraft): void {
  kept = n;
  write(JSON.stringify(n));
  window.dispatchEvent(new Event(NOTE_OFFERED));
}

/** Die bereitliegende Notiz für diesen Datensatz – genau einmal. */
export function takeNote(objectId: number): NoteDraft | null {
  const n = read() ?? kept;
  if (!n || n.object_id !== objectId) return null;
  kept = null;
  write(null);
  return n;
}

function read(): NoteDraft | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as NoteDraft) : null;
  } catch {
    return kept;      // kein Speicher: was die Seite hält
  }
}

function write(raw: string | null): void {
  try {
    if (raw) sessionStorage.setItem(KEY, raw);
    else sessionStorage.removeItem(KEY);
  } catch {
    kept = raw ? (JSON.parse(raw) as NoteDraft) : null;   // kein Speicher: die Seite hält ihn
  }
}
