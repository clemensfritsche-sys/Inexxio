/**
 * ►►► **Der Entwurf der nächsten Fassung überlebt das Wegklicken** (Vorlage und Artikel). ◄◄◄
 *
 * Was an einer Fassung geändert, aber nicht freigegeben ist, liegt je Datensatz in diesem Browser – wie der Entwurf
 * im «+» (`lib/draft`): eine Bequemlichkeit, kein Datensatz. `base` ist die Zahl der Fassungen, auf der er begann:
 * kommt inzwischen eine neue dazu, ist er **veraltet** und sagt es. Weg ist er mit «Freigeben» oder «Verwerfen».
 * Ohne Speicher im Browser geht nur das Behalten verloren.
 */

import { leftOver, type Proposal } from './proposal';

export interface VersionDraft {
  base: number;
  name: string;
  /** Der Inhalt der Fassung in der Form des Servers – gelesen über `formOf`, das jedes neue Feld kennt. */
  content: Record<string, unknown>;
  /** Der Wechsel zur nächsten Fassung (nur Artikel). */
  change?: Record<string, unknown>;
  /** Der Grund, so weit getippt. */
  reason?: string;
  /** Der Vorschlag, der ihn ausfüllte – mit der Freigabe ist er erledigt, auch nach einem Neuladen der Seite. */
  handgriff?: number;
  /** Seine Fassung – wurde er inzwischen geändert, ist dieser Entwurf nicht mehr der Vorschlag. */
  rev?: number;
  /** Was aus dem Vorschlag nicht hineinpasste. */
  left?: string[];
}

const key = (nr: number) => `inexxio.version.draft.${nr}`;

export function loadVersionDraft(nr: number): VersionDraft | null {
  try {
    const d = JSON.parse(localStorage.getItem(key(nr)) || 'null') as Partial<VersionDraft> | null;
    if (!d || typeof d.base !== 'number' || typeof d.name !== 'string' || !d.content || typeof d.content !== 'object') return null;
    return { base: d.base, name: d.name, content: d.content, ...(d.change ? { change: d.change } : {}),
      ...(typeof d.reason === 'string' ? { reason: d.reason } : {}),
      ...(typeof d.handgriff === 'number' ? { handgriff: d.handgriff, rev: d.rev ?? 0 } : {}),
      ...(Array.isArray(d.left) ? { left: d.left.map(String) } : {}) };
  } catch { return null; }   // kein Speicher im Browser oder unlesbar: kein Entwurf
}

/** `null` = es gibt nichts zu behalten. */
export function saveVersionDraft(nr: number, draft: VersionDraft | null): void {
  try {
    if (draft) localStorage.setItem(key(nr), JSON.stringify(draft));
    else localStorage.removeItem(key(nr));
  } catch { /* kein Speicher im Browser: der Entwurf lebt nur, solange der Datensatz offen ist */ }
}

/** Der Entwurf eines Vorschlags, wenn es (nicht mehr) freizugeben gibt – die Kachel sagt es, statt zu fehlen. */
export const sameSentence = (latest: number) =>
  `Fassung ${latest} ist schon genau so. Es gibt nichts freizugeben, der Vorschlag kann weg («Nicht mehr nötig»).`;

/** ►► **Der Satz zum Entwurf** – vor der ersten Fassung, danach, und wenn inzwischen eine andere freigab. ◄◄ */
export function draftSentence(base: number, latest: number): string {
  if (base < latest) {
    return `Dieser Entwurf begann ${base ? `mit Fassung ${base}` : 'vor der ersten Fassung'}, inzwischen gibt es Fassung ${latest}. Mit der Freigabe gingen deren `
      + 'Änderungen verloren. Vergleichen Sie, oder verwerfen Sie ihn.';
  }
  return `Entwurf, nur in diesem Browser. Er gilt erst, wenn Sie Fassung ${latest + 1} freigeben.`;
}

/** Eine Fassung aus einem Vorschlag – wartet, bis ihr Datensatz dasteht: der Klick kommt oft von einem anderen. */
interface ProposedVersion { nr: number; handgriff: number; rev: number; at: string; proposal: Proposal }
let proposed: ProposedVersion | null = null;
export const VERSION_PROPOSED = 'ix:version-proposed';

/**
 * ►►► **Ein Vorschlag füllt die nächste Fassung aus** (Artikel und Vorlage) – freigegeben wird sie am Datensatz. ◄◄◄ Ein
 * eigener Entwurf geht dabei nie still verloren: der Satz sagt, was zuerst zu tun ist. Steht derselbe Vorschlag schon
 * darin, bleibt, was daran geändert wurde.
 */
export function proposeVersion(p: ProposedVersion): void {
  const kept = loadVersionDraft(p.nr);
  if (kept?.handgriff === p.handgriff && kept.rev === p.rev) return;
  if (kept) {
    throw new Error('Hier liegt schon ein Entwurf der nächsten Fassung. Bitte ihn zuerst freigeben oder verwerfen, dann den Vorschlag öffnen.');
  }
  proposed = p;
  window.dispatchEvent(new Event(VERSION_PROPOSED));
}

/** Der wartende Vorschlag dieses Datensatzes als Entwurf – genau einmal. `versions` = wann die Fassungen freigegeben
 *  wurden: kam seit dem Vorschlag eine dazu, ist der Entwurf veraltet und sagt es. `name` = wie er jetzt heisst. */
export function takeProposedVersion(nr: number, versions: readonly string[], name: string): VersionDraft | null {
  if (proposed?.nr !== nr) return null;
  const { handgriff, rev, at, proposal } = proposed;
  proposed = null;
  const b = proposal.body;
  const text = (v: unknown) => (typeof v === 'string' ? v : '');
  // Vor der ersten Fassung speichert der Name selbst: ein anderer Name im Vorschlag steht als nicht übernommen da.
  const used = ['content', 'reason', 'interchangeable', 'previous', 'use_up_until', 'use_up_order', 'kept', ...(versions.length || text(b.name).trim() === name.trim() ? ['name'] : [])];
  return {
    base: versions.filter((v) => Date.parse(v) <= Date.parse(at)).length, name: text(b.name), reason: text(b.reason), handgriff, rev, left: leftOver(proposal, used),
    content: b.content && typeof b.content === 'object' ? b.content as Record<string, unknown> : {},
    change: { interchangeable: b.interchangeable ?? null, previous: b.previous ?? null,
      until: text(b.use_up_until), order: typeof b.use_up_order === 'number' ? b.use_up_order : null,
      // «Gilt weiter» bestätigt ein Mensch: ein Vorschlag nennt es, angekreuzt wird es hier
      kept: [] },
  };
}
