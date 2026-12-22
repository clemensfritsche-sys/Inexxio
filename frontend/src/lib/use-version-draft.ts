import { useEffect, useState } from 'react';
import { loadVersionDraft, saveVersionDraft, type VersionDraft } from './version-draft';

/**
 * ►► **Der Entwurf eines Datensatzes mit Fassungen** (`lib/version-draft`) – der Stand der Eingabe, im Browser
 * behalten, solange er anders ist als die jüngste Fassung. ◄◄ `fresh` = wie die jüngste Fassung, `read` = aus dem
 * Behaltenen, `write` = was behalten wird (`null`: nichts geändert). Gab inzwischen jemand anderes frei und ist hier
 * nichts getippt, folgt die Eingabe der neuen Fassung.
 */
export function useVersionDraft<F>(nr: number, latest: number, { fresh, read, write }: {
  fresh: () => F; read: (d: VersionDraft) => F; write: (form: F) => Omit<VersionDraft, 'base'> | null;
}) {
  const [s, setS] = useState<{ form: F; base: number; typed: boolean }>(() => {
    const kept = loadVersionDraft(nr);
    return kept ? { form: read(kept), base: kept.base, typed: true } : { form: fresh(), base: latest, typed: false };
  });
  if (!s.typed && s.base !== latest) setS({ form: fresh(), base: latest, typed: false });
  const kept = s.typed ? write(s.form) : null;
  const json = kept && JSON.stringify({ ...kept, base: s.base });
  useEffect(() => { saveVersionDraft(nr, json ? JSON.parse(json) as VersionDraft : null); }, [nr, json]);
  return {
    form: s.form, base: s.base, dirty: !!kept,
    setForm: (next: F | ((f: F) => F)) => setS((x) => ({
      ...x, typed: true, form: typeof next === 'function' ? (next as (f: F) => F)(x.form) : next })),
    /** «Verwerfen» und nach der Freigabe (`form`, `base` der neuen Fassung). */
    reset: (form: F = fresh(), base = latest) => { saveVersionDraft(nr, null); setS({ form, base, typed: false }); },
  };
}
