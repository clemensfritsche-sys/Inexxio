import { useEffect, useState } from 'react';
import { loadVersionDraft, saveVersionDraft, takeProposedVersion, VERSION_PROPOSED, type VersionDraft } from './version-draft';

/** Was die Kachel «Freigeben» vom Entwurf braucht. */
export interface ReleaseDraft {
  dirty: boolean; base: number; reason: string; setReason: (reason: string) => void; left: string[]; handgriff: number | null; reset: () => void;
}

interface State<F> { form: F; base: number; typed: boolean; reason: string; origin: Pick<VersionDraft, 'handgriff' | 'rev' | 'left'> }
const EMPTY = { typed: false, reason: '', origin: {} };

function filled<F>(d: VersionDraft, read: (d: VersionDraft) => F): State<F> {
  return { form: read(d), base: d.base, typed: true, reason: d.reason ?? '',
    origin: d.handgriff ? { handgriff: d.handgriff, rev: d.rev, left: d.left } : {} };
}

/**
 * ►► **Der Entwurf eines Datensatzes mit Fassungen** (`lib/version-draft`) – der Stand der Eingabe, im Browser
 * behalten, solange er anders ist als die jüngste Fassung. ◄◄ `fresh` = wie die jüngste Fassung, `read` = aus dem
 * Behaltenen (`typed` = was eben noch getippt war), `write` = was behalten wird (`null`: nichts geändert). Gab inzwischen jemand anderes frei und ist hier
 * nichts getippt, folgt die Eingabe der neuen Fassung. **Ein Vorschlag füllt ihn aus** (`proposeVersion`), samt Grund.
 */
export function useVersionDraft<F>(now: { object_id: number; name: string; versions: readonly { released_at: string }[] }, { fresh, read, write }: {
  fresh: () => F; read: (d: VersionDraft, typed?: F) => F; write: (form: F) => Pick<VersionDraft, 'name' | 'content' | 'change'> | null;
}) {
  const nr = now.object_id;
  const latest = now.versions.length;
  const [s, setS] = useState<State<F>>(() => {
    const kept = loadVersionDraft(nr);
    return kept ? filled(kept, read) : { ...EMPTY, form: fresh(), base: latest };
  });
  if (!s.typed && s.base !== latest) setS({ ...EMPTY, form: fresh(), base: latest });
  const kept = s.typed ? write(s.form) : null;
  const json = kept && JSON.stringify({ ...kept, base: s.base, ...s.origin, ...(s.reason ? { reason: s.reason } : {}) });
  useEffect(() => { saveVersionDraft(nr, json ? JSON.parse(json) as VersionDraft : null); }, [nr, json]);
  useEffect(() => {
    const take = () => {
      const given = takeProposedVersion(nr, now.versions.map((v) => v.released_at), now.name);
      // Ein eben getippter Name (vor der ersten Fassung) und Grund bleiben.
      if (given) setS((x) => filled({ ...given, reason: x.reason.trim() ? x.reason : given.reason }, (d) => read(d, x.form)));
    };
    take();
    window.addEventListener(VERSION_PROPOSED, take);
    return () => window.removeEventListener(VERSION_PROPOSED, take);
  });
  return {
    form: s.form, base: s.base, dirty: !!kept,
    setForm: (next: F | ((f: F) => F)) => setS((x) => ({
      ...x, typed: true, form: typeof next === 'function' ? (next as (f: F) => F)(x.form) : next })),
    /** «Verwerfen» und nach der Freigabe (`form`, `base` der neuen Fassung). */
    reset: (form: F = fresh(), base = latest) => { saveVersionDraft(nr, null); setS({ ...EMPTY, form, base }); },
    reason: s.reason, setReason: (reason: string) => setS((x) => ({ ...x, reason })),
    /** Der Vorschlag, aus dem er kommt, und was davon nicht hineinpasste. */
    handgriff: s.origin.handgriff ?? null, left: s.origin.left ?? [],
  };
}
