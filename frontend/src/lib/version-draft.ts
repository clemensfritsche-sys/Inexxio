/**
 * ►►► **Der Entwurf der nächsten Fassung überlebt das Wegklicken** (Vorlage und Artikel). ◄◄◄
 *
 * Was an einer Fassung geändert, aber nicht freigegeben ist, liegt je Datensatz in diesem Browser – wie der Entwurf
 * im «+» (`lib/draft`): eine Bequemlichkeit, kein Datensatz. `base` ist die Zahl der Fassungen, auf der er begann:
 * kommt inzwischen eine neue dazu, ist er **veraltet** und sagt es. Weg ist er mit «Freigeben» oder «Verwerfen».
 * Ohne Speicher im Browser geht nur das Behalten verloren.
 */

export interface VersionDraft {
  base: number;
  name: string;
  /** Der Inhalt der Fassung in der Form des Servers – gelesen über `formOf`, das jedes neue Feld kennt. */
  content: Record<string, unknown>;
  /** Der Wechsel zur nächsten Fassung (nur Artikel). */
  change?: Record<string, unknown>;
}

const key = (nr: number) => `inexxio.version.draft.${nr}`;

export function loadVersionDraft(nr: number): VersionDraft | null {
  try {
    const d = JSON.parse(localStorage.getItem(key(nr)) || 'null') as Partial<VersionDraft> | null;
    if (!d || typeof d.base !== 'number' || typeof d.name !== 'string' || !d.content || typeof d.content !== 'object') return null;
    return { base: d.base, name: d.name, content: d.content, ...(d.change ? { change: d.change } : {}) };
  } catch { return null; }   // kein Speicher im Browser oder unlesbar: kein Entwurf
}

/** `null` = es gibt nichts zu behalten. */
export function saveVersionDraft(nr: number, draft: VersionDraft | null): void {
  try {
    if (draft) localStorage.setItem(key(nr), JSON.stringify(draft));
    else localStorage.removeItem(key(nr));
  } catch { /* kein Speicher im Browser: der Entwurf lebt nur, solange der Datensatz offen ist */ }
}

/** ►► **Der Satz zum Entwurf** – vor der ersten Fassung, danach, und wenn inzwischen eine andere freigab. ◄◄ */
export function draftSentence(base: number, latest: number): string {
  if (base < latest) {
    return `Dieser Entwurf begann ${base ? `mit Fassung ${base}` : 'vor der ersten Fassung'}, inzwischen gibt es Fassung ${latest}. Mit der Freigabe gingen deren `
      + 'Änderungen verloren. Vergleichen Sie, oder verwerfen Sie ihn.';
  }
  return `Entwurf, nur in diesem Browser. Er gilt erst, wenn Sie Fassung ${latest + 1} freigeben.`;
}
