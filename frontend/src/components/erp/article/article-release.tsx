'use client';

import { BadgeCheck } from 'lucide-react';
import { ApiError, api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { useDebouncedQuery } from '@/lib/queries';
import { ARTICLE_WORDS } from '@/lib/vocab';
import { WORDS } from '@/lib/words';
import { Label, Segmented } from '@/components/erp/controls';
import { Card } from '@/components/erp/detail-frame';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { ObjId } from '@/components/erp/obj-id';
import { GateLock } from '@/components/erp/gate-lock';
import { ObjectSelect } from '@/components/erp/object-select';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { sameSentence } from '@/lib/version-draft';
import { DraftBand, StoppedRelease } from '@/components/erp/version-draft-note';
import { DayField, Field } from '@/components/form/field';
import { changeOf, contentOf, onlyPapers, type ArticleForm, type ChangeForm } from '@/lib/article-draft';
import type { ReleaseDraft } from '@/lib/use-version-draft';
import type { Article, ArticleCheck } from '@/types';

const INTERCHANGE_TIP: Record<keyof typeof ARTICLE_WORDS.interchange, string> = {
  yes: 'Das neue Teil passt überall, wo das alte hinging – es bleibt derselbe Artikel, eine neue Fassung.',
  no: 'Es passt nicht überall – oder Sie sind nicht sicher: ein neuer Artikel mit eigener Nummer, der alte zeigt '
    + '«ersetzt durch». So kommt nie ein falsches Teil an einen alten Ort.',
};
const PREVIOUS_TIP: Record<keyof typeof ARTICLE_WORDS.previous, string> = {
  use_up: 'Die alte Fassung wird aufgebraucht, bis kein Stück mehr da ist – auf Wunsch spätestens bis zu einem Tag '
    + 'oder bis ein laufender Auftrag fertig ist.',
  blocked: 'Die alte Fassung ist ab sofort gesperrt, und wer etwas davon hat, wird zurückgerufen.',
};

/** **Einen laufenden Auftrag finden** – über Nummer oder Titel, dieselbe Suche wie jede Referenz. */
function findOrder(q: string) {
  return api.documentTargets(q).then((rows) => rows
    .filter((r) => r.type === 'order').map((r) => ({ object_id: r.object_id, name: r.label })));
}

/** ►► **Die Frage R20** – ab der zweiten Fassung: «Passt das neue Teil überall, wo das alte hinging?» ohne
 *  Vorbelegung (im Zweifel Nein); bei Ja dazu, was mit der Vorfassung geschieht (aufbrauchen, auf Wunsch spätestens
 *  bis … · gesperrt). ◄◄ */
function ChangeQuestion({ change, set, at, papers, recall }: {
  change: ChangeForm; set: (c: ChangeForm) => void; at: (field: string) => string | null;
  /** Nur die Unterlagen sind anders – das Teil bleibt dasselbe. */
  papers: boolean;
  /** Was die Sperre der bisherigen Fassung zurückruft (Server). */
  recall?: string | null;
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {papers && !change.interchangeable && (
        <button type="button" className="erp-actbtn erp-actbtn-neutral" style={{ alignSelf: 'flex-start' }}
          data-tip="Beantwortet beide Fragen: Das Teil passt überall, und die bisherige Fassung wird aufgebraucht."
          onClick={() => set({ ...change, interchangeable: 'yes', previous: 'use_up' })}>
          Nur Unterlagen, Teil unverändert
        </button>
      )}
      <div>
        <Label missing={!change.interchangeable}>Passt das neue Teil überall, wo das alte hinging?</Label>
        <Segmented value={change.interchangeable ?? ''} onChange={(v) => set({ ...change, interchangeable: v as ChangeForm['interchangeable'] })}
          options={(Object.keys(ARTICLE_WORDS.interchange) as (keyof typeof ARTICLE_WORDS.interchange)[])
            .map((k) => ({ value: k, label: ARTICLE_WORDS.interchange[k], tip: INTERCHANGE_TIP[k] }))} />
        <div style={{ marginTop: 6 }}><Quiet>Im Zweifel Nein – das gibt einen neuen Artikel.</Quiet></div>
        {at('interchangeable') && <ErrorText msg={at('interchangeable')!} />}
      </div>
      {change.interchangeable === 'yes' && (
        <div>
          <Label missing={!change.previous}>Die bisherige {WORDS.version}</Label>
          <Segmented value={change.previous ?? ''} onChange={(v) => set({ ...change, previous: v as ChangeForm['previous'] })}
            options={(Object.keys(ARTICLE_WORDS.previous) as (keyof typeof ARTICLE_WORDS.previous)[])
              .map((k) => ({ value: k, label: ARTICLE_WORDS.previous[k], tip: PREVIOUS_TIP[k] }))} />
          {at('previous') && <ErrorText msg={at('previous')!} />}
          {change.previous === 'blocked' && recall && (
            <p style={{ margin: '8px 0 0', fontSize: 14, color: 'var(--fg-1)' }}><b style={{ fontWeight: 600 }}>{recall}</b> Sie werden zurückgerufen, sobald die neue gilt.</p>
          )}
          {change.previous === 'use_up' && (
            <div style={{ maxWidth: 220, marginTop: 12 }}>
              <DayField name="use_up_until" label="Spätestens bis (freiwillig)" value={change.until}
                info="Leer: bis kein Stück der alten Fassung mehr da ist. Mit Tag: danach gesperrt."
                onChange={(until) => set({ ...change, until })} error={at('use_up_until')} />
            </div>
          )}
          {change.previous === 'use_up' && (
            <div style={{ maxWidth: 'min(100%, 360px)', marginTop: 12 }}>
              <ObjectSelect label="Bis Auftrag fertig ist (freiwillig)" value={change.order}
                onChange={(order) => set({ ...change, order })} find={findOrder} kind="object"
                placeholder="Nummer oder Titel des Auftrags" scanLabel="Auftrag" />
              <Quiet>Die alte Fassung gilt, bis dieser Auftrag jeden Schritt erledigt hat – dann ist sie aufgebraucht.</Quiet>
              {at('use_up_order') && <ErrorText msg={at('use_up_order')!} />}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/** ►► **«Gilt weiter»** – das 3D-Modell ist neu: je alte Unterlage ein Haken, dass sie auch zum neuen Teil passt. Sonst
 *  ersetzt oder entfernt man sie im Inhalt. ◄◄ */
function StillValid({ stale, files, change, set, error }: {
  stale: number[]; files: ArticleForm['files']; change: ChangeForm; set: (c: ChangeForm) => void; error: string | null;
}) {
  if (!stale.length) return null;
  return (
    <div data-field="kept" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <Label missing={stale.some((nr) => !change.kept.includes(nr))}>Das 3D-Modell ist neu – was gilt weiter?</Label>
      {stale.map((nr) => {
        const f = files.find((x) => x.doc === nr);
        return (
          <label key={nr} style={{ display: 'flex', gap: 8, alignItems: 'baseline', cursor: 'pointer', fontSize: 14 }}>
            <input type="checkbox" checked={change.kept.includes(nr)}
              onChange={(e) => set({ ...change, kept: e.target.checked ? [...change.kept, nr] : change.kept.filter((k) => k !== nr) })} />
            <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}>
              {f ? ARTICLE_WORDS.role[f.role] : 'Unterlage'} <ObjId value={nr} /> {f?.note}
            </span>
          </label>
        );
      })}
      <Quiet>Passt eine nicht mehr, im Inhalt ersetzen oder entfernen.</Quiet>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** Der Vergleich zur jüngsten Fassung: je Teil alt → neu (vom Server, `/check`). */
function Diff({ check }: { check: ArticleCheck }) {
  if (!check.diff.length) return null;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
      <Label>Was sich ändert</Label>
      {check.diff.map((d) => (
        <div key={d.field} style={{ color: 'var(--fg-2)', overflowWrap: 'anywhere' }}>
          <span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>{d.word}</span>{': '}
          {d.kind === 'new' ? <>neu {d.new}</> : d.kind === 'gone' ? <>weg (war {d.old})</> : <>{d.old} → {d.new}</>}
        </div>
      ))}
    </div>
  );
}

/** Was die Antwort des Servers sagt – die zweite Person (T9) und die neue Nummer (R20) als Satz. */
function Consequence({ check }: { check: ArticleCheck }) {
  if (check.new_number) {
    return <Quiet>Das ergibt einen neuen Artikel mit eigener Nummer; dieser zeigt danach «ersetzt durch».</Quiet>;
  }
  if (check.needs_second) {
    return <Quiet>Sicherheitsrelevant: die {WORDS.version} gilt erst, wenn eine zweite Person sie bestätigt.</Quiet>;
  }
  return null;
}

/** Warum es gerade nichts freizugeben gibt: das Schloss, oder noch nichts geändert – sonst steht nichts da. */
export function ReleaseHint({ article, dirty }: { article: Article; dirty: boolean }) {
  const n = article.versions.length;
  if (!article.may_release) return <GateLock sentence={article.release_problem ?? ''} />;
  return n && !dirty ? <Quiet>Ändern Sie etwas, dann entsteht {WORDS.version} {n + 1}.</Quiet> : null;
}

/**
 * ►►► **Die nächste Fassung freigeben – eine eigene Kachel neben dem Inhalt**, da, sobald es etwas freizugeben gibt: was
 * geändert ist und wie es gilt, steht neben dem Feld, nicht erst unter dem letzten. Geprüft beim Tippen (`/check`, nichts gespeichert): Vergleich, Lücken am
 * Feld, die Folge (zweite Person, neue Nummer). Nach der ersten Fassung erst bei einer Änderung; der Knopf ist
 * das Schloss mit dem Satz des Servers, solange etwas fehlt (R84). ◄◄◄ `onReleased` bekommt den Artikel, an dem
 * die Fassung steht – bei «Nein» ist es der neue.
 */
export function ArticleRelease({ article, form, name, change, draft, at, onChange, onAt, onReset, onReleased }: {
  article: Article; form: ArticleForm; name: string; change: ChangeForm; draft: ReleaseDraft;
  at: (field: string) => string | null; onChange: (c: ChangeForm) => void;
  onAt: (fields: Record<string, string>) => void; onReset: () => void; onReleased: (a: Article) => void;
}) {
  const { dirty, base, reason, setReason } = draft;
  const { busy, error, run } = useAction('Nicht freigegeben.');
  const n = article.versions.length + 1;
  const first = n === 1;
  const asks = !first && dirty;
  const body = { content: contentOf(form), reason, ...(first ? { kept: [] } : changeOf(change)) };
  const check = useDebouncedQuery({
    name: `article-${article.object_id}`, input: !article.may_release || (!first && !dirty) ? null : body,
    ask: (b, req) => api.checkArticle(article.object_id, b, req), what: 'Prüfung',
  });
  const stopped = !article.may_release ? article.release_problem ?? '' : !asks && !first ? sameSentence(n - 1) : null;
  if (stopped != null) return draft.handgriff ? <StoppedRelease n={n} sentence={stopped} onReset={onReset} /> : null;
  const refused = check.error instanceof ApiError ? check.error : null;
  const c = check.data;
  const release = () => void run(async () => {
    const done = await api.releaseArticleVersion(article.object_id, { ...body, name: name.trim() || null });
    onReleased(done);
  }, (e) => { if (e instanceof ApiError) onAt({ ...(e.fields ?? {}), ...(e.field ? { [e.field]: e.message } : {}) }); });
  const halt = refused?.message ?? (c?.problem && c.problem_field !== 'reason' ? c.problem : null);
  return (
    <Card title={`${WORDS.version} ${n} freigeben`} icon={BadgeCheck} jump="Freigeben" anchor="freigeben">
      {dirty && <DraftBand base={base} latest={n - 1} />}
      <ProposalLeft items={draft.left} />
      {c && <Diff check={c} />}
      {asks && c && <StillValid stale={c.stale ?? []} files={form.files} change={change} set={onChange} error={at('kept')} />}
      {asks && <ChangeQuestion change={change} set={onChange} at={at} papers={!!c && onlyPapers(c.diff)} recall={c?.recall} />}
      {c && <Consequence check={c} />}
      <Field name="reason" label="Grund" value={reason} onChange={setReason} rows={2} maxLength={2000} required
        placeholder={first ? 'Erste Fassung' : 'Was ändert sich und warum?'} />
      {error && <ErrorText msg={error} />}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        {halt || !reason.trim()
          ? <GateLock sentence={halt ?? 'Es fehlt der Grund.'} />
          : (
            <button type="button" className="erp-actbtn erp-actbtn-main" disabled={busy || check.isFetching}
              onClick={release}>
              {c?.new_number ? 'Neuen Artikel freigeben' : `${WORDS.version} ${n} freigeben`}
            </button>
          )}
        {dirty && (
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy}
            onClick={onReset}>
            Verwerfen
          </button>
        )}
      </div>
    </Card>
  );
}
