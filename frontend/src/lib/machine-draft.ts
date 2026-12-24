/**
 * ►►► **Ein angefangenes Papier für die Mappe zur Konformität überlebt das Schliessen** ◄◄◄ – Risikobeurteilung und
 * Betriebsanleitung brauchen oft mehr als eine Sitzung. Wie jeder Entwurf (`lib/draft`): nur in diesem Browser, eine
 * Bequemlichkeit, kein Datensatz. Weg ist er, sobald das Papier in der Mappe steht. Gelesen wird er als das, was er ist:
 * Daten aus dem Speicher des Browsers, der Server prüft jede Runde neu.
 */

export interface MachineKey { piece: number; kind: 'risk' | 'manual' }
export interface MachineDraft { turns: { who: 'user' | 'ai'; text: string }[]; current: unknown; language?: string }

const key = (m: MachineKey) => `inexxio.machine.draft.${m.piece}.${m.kind}`;

export function loadMachineDraft(m: MachineKey): MachineDraft | null {
  try {
    const d = JSON.parse(localStorage.getItem(key(m)) || 'null') as Partial<MachineDraft> | null;
    return d && Array.isArray(d.turns) && d.turns.length && d.current ? { turns: d.turns, current: d.current, language: d.language } : null;
  } catch { return null; }   // kein Speicher im Browser oder unlesbar: von vorn
}

/** `null` = das Papier ist in der Mappe, es gibt nichts mehr zu behalten. Die Antwort: liess es sich behalten? Hier steckt
 *  viel Arbeit darin – wer es nicht kann (Speicher voll oder gesperrt), sagt es der Person. */
export function saveMachineDraft(m: MachineKey, draft: MachineDraft | null): boolean {
  try {
    if (draft) localStorage.setItem(key(m), JSON.stringify(draft));
    else localStorage.removeItem(key(m));
    return true;
  } catch { return false; }
}
