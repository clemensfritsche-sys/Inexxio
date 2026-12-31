'use client';

import { useContext, useMemo, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Ban, CheckCircle2, Clock, Layers, Package, PencilRuler, Printer, RefreshCw } from 'lucide-react';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { articleStatus } from '@/lib/record-status';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { saveFile } from '@/lib/save-file';
import { useAction } from '@/lib/use-action';
import { useAutosaveValue } from '@/lib/use-autosave';
import { formatWhen, day } from '@/lib/when';
import { ARTICLE_WORDS, lookup } from '@/lib/vocab';
import { WORDS, SEP } from '@/lib/words';
import { Card, DetailBody, DetailHeader, RecordPane, TileRow, TileStack } from '@/components/erp/detail-frame';
import { IdentText } from '@/components/erp/ident-text';
import { StatusBadge } from '@/components/erp/fields';
import { HistoryCard } from '@/components/erp/history';
import { Pinned } from '@/components/erp/pinned';
import { ErrorText } from '@/components/erp/hints';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { TodoTiles } from '@/components/erp/overview-ui';
import { RecallCard } from '@/components/erp/recall-card';
import { DetailSkeleton } from '@/components/erp/skeleton';
import { Field } from '@/components/form/field';
import { SaveStatusIndicator } from '@/components/form/save-status';
import { printHtml } from '@/lib/print-paper';
import { contentOf, dirtyOf, formOf, NO_CHANGE, type ArticleForm, type ChangeForm, type OnshapeLink } from '@/lib/article-draft';
import { TodoContext } from '@/lib/todo';
import { settleProposal } from '@/lib/assistant';
import { useVersionDraft } from '@/lib/use-version-draft';
import { DraftBadge } from '@/components/erp/version-draft-note';
import { ArticleContent, OnshapeLinkText, StepOpen } from './article-content';
import { ArticleRelease, ReleaseHint } from './article-release';
import { ArticleOverview, ArticleStart } from './article-overview';
import { ArticleBooks } from './article-books';
import { ArticleSaleCard } from './article-sale';
import { ArticlePieces, ArticleStock } from '@/components/erp/piece/article-stock';
import type { Article, ArticleVersion } from '@/types';

/**
 * ►►► **Ein Artikel** – was wir bauen, kaufen oder nutzen, mit Fassungen (Neubau E8, Zielbild Teil 3). ◄◄◄ Der
 * Datensatz ist eine Query; die Seite füllt sich einmal. `initial` ist die Zeile des Feeds – dieselbe Form.
 */
export function ArticleDetail({ objectId, initial }: {
  objectId: number; initial?: Article | null;
}) {
  const query = useQuery({
    queryKey: qk.article(objectId),
    queryFn: ({ signal }) => api.article(objectId, { signal }),
    initialData: initial ?? undefined,
    meta: { what: 'Artikel' },
  });
  if (!query.data) {
    return query.error
      ? <div className="flex-1 flex items-center justify-center text-sm" style={{ color: 'var(--danger)' }}>{query.error.message}</div>
      : <DetailSkeleton tiles />;
  }
  return <ArticlePage key={objectId} article={query.data} />;
}

/** Was am Entwurf eines Artikels eingegeben ist: Inhalt, Wechsel, Name. */
interface Draft { form: ArticleForm; change: ChangeForm; name: string }

/** Die Seite: Kopf (Name, Nummer, gültige Fassung), dann Kacheln: Überblick und **Bestand** – danach fragt man täglich,
 *  geändert wird selten –, was zu tun ist, Inhalt mit Freigabe, Fassungen und Stammdaten, Verlauf. **Vor der ersten
 *  Fassung steht der Inhalt vorne**, statt leerer Zahlen sagt die schwarze Kachel, was noch fehlt. */
function ArticlePage({ article }: { article: Article }) {
  const qc = useQueryClient();
  const nav = useErpNav();
  const id = article.object_id;
  const put = (a: Article) => qc.setQueryData(qk.article(a.object_id), a);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  // ►► **Der Name gehört zur Fassung**: vor der ersten speichert er selbst, danach geht er mit der nächsten. ◄◄
  const free = !article.rename_problem;
  const count = article.versions.length;
  // Der Entwurf der nächsten Fassung – bleibt bis zum Freigeben oder Verwerfen im Browser.
  const start = (a: Article): Draft => ({ form: formOf(a), change: NO_CHANGE, name: a.name });
  const draft = useVersionDraft<Draft>(article, {
    fresh: () => start(article),
    read: (d, typed) => ({ form: formOf({ draft: d.content }), change: { ...NO_CHANGE, ...d.change },
      name: (free ? typed?.name : d.name) || article.name }),
    write: (x) => (dirtyOf(article, x.form) || (!free && x.name.trim() !== article.name)
      ? { name: x.name, content: contentOf(x.form), change: { ...x.change } } : null),
  });
  const { form, change, name } = draft.form;
  const dirty = draft.dirty;
  const named = useMemo(() => ({ name }), [name]);
  const { status, errorMsg } = useAutosaveValue(named, async (v) => {
    if (!free || !v.name.trim() || v.name.trim() === article.name) return;
    put(await api.updateArticle(id, { name: v.name.trim() }));
  });
  const set = (p: Partial<ArticleForm>) => { draft.setForm((x) => ({ ...x, form: { ...x.form, ...p } })); setFieldErrors({}); };
  const at = (f: string) => fieldErrors[f] ?? null;
  const reset = () => { draft.reset(); setFieldErrors({}); };
  const released = (a: Article) => {
    if (draft.handgriff) settleProposal(draft.handgriff, a.object_id);
    put(a);
    if (a.object_id !== id) { draft.reset(); nav?.(a.object_id); return; }
    draft.reset(start(a), a.versions.length);
  };
  const readOnly = !article.may_release;
  const todo = useContext(TodoContext).get(id)?.items ?? [];
  // ►► **Am Ding selbst «Fassung n»**, der Strich nur, wo man sie von aussen nennt (U22) – keine Nummer doppelt. ◄◄
  const valid = article.versions.find((v) => v.version_nr === article.version_nr);
  return (
    <div className="flex-1 flex flex-col min-h-0">
      <DetailHeader type="article" title={(free ? name.trim() : article.name) || null} placeholder="Ohne Name"
        objectId={id} status={articleStatus(article) ?? undefined}
        right={<SaveStatusIndicator status={status} errorMsg={errorMsg} />}
        actions={valid && (
          <span className="ix-tnum" style={{ fontSize: 13, color: 'var(--fg-3)' }}
            data-tip={`Die gültige ${WORDS.version} – aussen (Etikett, Bestellung) heisst sie «${valid.version_nr}».`}
            data-tip-pos="bottom">{`${WORDS.version} ${valid.n}`}</span>
        )} />
      <RecordPane tiles>
        <DetailBody tiles>
          <Pinned objectId={id} />
          {count > 0 && <TileRow cols="5-7"><ArticleOverview article={article} /><ArticleStock article={article} /></TileRow>}
          {count > 0 && <ArticlePieces article={article} />}
          <TodoTiles items={todo} />
          <RecallCard objectId={id} />
          {/* Ohne Entwurf stehen die Stammdaten neben dem Inhalt; mit der Freigabe daneben rücken sie darunter – dasselbe Bauteil. */}
          <div className={count > 0 && !dirty ? 'erp-tilerow is-7-5 is-side' : 'erp-tilerow is-7-5 is-below'}>
            <Card title="Inhalt" icon={PencilRuler} jump anchor="inhalt" info={`Was in der nächsten ${WORDS.version} steht – es gilt erst mit ihr.`}
              right={dirty && <DraftBadge base={draft.base} latest={count} />}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
                <ReleaseHint article={article} dirty={dirty} />
                <Field name="name" label="Name" required value={name} onChange={(n) => draft.setForm((x) => ({ ...x, name: n }))} maxLength={200} readOnly={readOnly}
                  info={`Der Name gehört zur ${WORDS.version} – nach der ersten ändert er sich nur mit der nächsten.`} />
                <ArticleContent articleId={id} form={form} set={set} at={at} readOnly={readOnly} />
              </div>
            </Card>
            <TileStack>
              {!count && <ArticleStart article={article} name={name} form={form} />}
              <ArticleRelease article={article} form={form} name={free ? '' : name} change={change} draft={draft} at={at}
                onChange={(c) => { draft.setForm((x) => ({ ...x, change: c })); setFieldErrors({}); }}
                onAt={setFieldErrors} onReset={reset} onReleased={released} />
              {count > 0 && (
                <Card title={`${WORDS.version}en`} icon={Layers} jump anchor="fassungen"><Versions article={article} onChanged={put} /></Card>)}
              {!count && <ArticleStock article={article} />}
            </TileStack>
            <ArticleBooks article={article} onChanged={put} />
          </div>
          <ArticleSaleCard articleId={id} step={valid?.step?.object_id ?? null} />
          <HistoryCard objectId={id} name={article.name ?? undefined} />
        </DetailBody>
      </RecordPane>
    </div>
  );
}

/** Der Zustand einer Fassung als Etikett mit Wort (abgeleitet am Server). */
const STATE_CFG: Record<keyof typeof ARTICLE_WORDS.state, StatusCfg> = {
  valid: { label: ARTICLE_WORDS.state.valid, ...TONE.done, icon: CheckCircle2 },
  waiting: { label: ARTICLE_WORDS.state.waiting, ...TONE.pending, icon: Clock },
  use_up: { label: ARTICLE_WORDS.state.use_up, ...TONE.pending, icon: Clock },
  blocked: { label: ARTICLE_WORDS.state.blocked, ...TONE.danger, icon: Ban },
  skipped: { label: ARTICLE_WORDS.state.skipped, ...TONE.closed },
  // E9: «aufbrauchen» ohne freies Stück mehr – fertig.
  used_up: { label: ARTICLE_WORDS.state.used_up, ...TONE.closed },
};

/** Das Etikett 62 × 29 mm drucken – das HTML vom Server, der Druck des Browsers. */
async function printLabel(article: number, n: number): Promise<void> {
  await printHtml(await api.articleLabel(article, n));
}

/**
 * **Die Fassungen** – die jüngste zuoberst: «Nr-n», Name, Grund, Zustand (gültig · wartet · aufbrauchen bis … ·
 * gesperrt), wer, wann, die Unterlagen und das Paket für den Lieferanten. Eine wartende bestätigt eine zweite Person (T9) – nie, wer freigab; der
 * Grund steht im Hover. Eingefroren (R19).
 */
function Versions({ article, onChanged }: { article: Article; onChanged: (a: Article) => void }) {
  const { busy, error, run } = useAction('Nicht bestätigt.');
  const label = useAction('Etikett nicht gedruckt.');
  const pack = useAction('Paket nicht erstellt.');
  const again = useAction('Nicht nach Onshape geschrieben.');
  const nav = useErpNav();
  return (
    <div style={{ display: 'flex', flexDirection: 'column' }}>
      {error && <ErrorText msg={error} />}
      {label.error && <ErrorText msg={label.error} />}
      {pack.error && <ErrorText msg={pack.error} />}
      {again.error && <ErrorText msg={again.error} />}
      {[...article.versions].reverse().map((v) => (
        <VersionRow key={v.n} v={v} busy={busy || label.busy || again.busy || pack.busy} onOpen={nav}
          onConfirm={() => void run(async () => onChanged(await api.confirmArticleVersion(article.object_id, v.n)))}
          onPackage={() => void pack.run(async () => saveFile(await api.articlePackage(article.object_id, v.n), `${v.version_nr}.zip`))}
          onLabel={() => void label.run(() => printLabel(article.object_id, v.n))}
          onRewrite={() => void again.run(async () => onChanged(await api.rewriteArticleOnshape(article.object_id, v.n)))} />
      ))}
    </div>
  );
}

function VersionRow({ v, busy, onOpen, onConfirm, onLabel, onRewrite, onPackage }: {
  v: ArticleVersion; busy: boolean; onOpen: ((id: number) => void) | null;
  onConfirm: () => void; onLabel: () => void; onRewrite: () => void; onPackage: () => void;
}) {
  const w = formatWhen(v.released_at);
  const cfg = lookup(STATE_CFG, v.state);
  const ends = v.state === 'use_up'
    ? [v.until ? `spätestens bis ${day(v.until)}` : null, v.until_order ? `bis Auftrag ${v.until_order} fertig ist` : null]
      .filter(Boolean).join(', ')
    : '';
  const state = cfg && ends ? { ...cfg, label: `${cfg.label}, ${ends}` } : cfg;
  const link = (v.content as { onshape?: OnshapeLink | null }).onshape ?? null;
  const printable = v.state === 'valid' || v.state === 'use_up';
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 6, padding: '10px 0', borderBottom: '1px solid var(--border-1)' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, minWidth: 0, flexWrap: 'wrap' }}>
        <span className="ix-tnum" style={{ flex: 'none', fontWeight: 600, fontSize: 13, color: 'var(--fg-1)' }}><IdentText text={v.version_nr} /></span>
        {state && <StatusBadge cfg={state} />}
        <span style={{ flex: '1 1 220px', minWidth: 0, fontSize: 13, color: 'var(--fg-2)', overflowWrap: 'anywhere' }}>
          <span style={{ color: 'var(--fg-1)' }}>{v.name}</span>{SEP}{v.reason}
        </span>
        <span style={{ flex: 'none', fontSize: 12, color: 'var(--fg-3)' }}>{v.released_by?.name}</span>
        <span className="ix-tnum" style={{ flex: 'none', fontSize: 12, color: 'var(--fg-3)' }} data-tip={w.title}>{w.text}</span>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap', fontSize: 12, color: 'var(--fg-3)' }}>
        {link && <OnshapeLinkText link={link} />}
        {v.step && <StepOpen step={v.step.object_id} onOpen={onOpen} />}
        {(v.files ?? []).map((f) => (
          <span key={f.document.object_id}>
            {lookup(ARTICLE_WORDS.role, f.role)} <ObjId value={f.document.object_id} />{f.note ? ` ${f.note}` : ''}
          </span>
        ))}
        {v.onshape_note && (
          <span style={{ color: v.onshape === 'failed' ? 'var(--danger)' : 'var(--fg-3)' }}>{v.onshape_note}</span>
        )}
        {v.may_rewrite && (
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={onRewrite}
            data-tip="Die Nummer dieser Fassung jetzt ans Teil in Onshape schreiben.">
            <RefreshCw size={14} aria-hidden /> Nummer nach Onshape
          </button>
        )}
        {v.confirmed_by && <span>bestätigt von {v.confirmed_by.name}</span>}
        {v.state === 'waiting' && (v.may_confirm
          ? <button type="button" className="erp-actbtn erp-actbtn-main" disabled={busy} onClick={onConfirm}>Bestätigen</button>
          : v.confirm_problem && <span>{v.confirm_problem}</span>)}
        {printable && (
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={onLabel}
            data-tip="Etikett 62 × 29 mm mit QR – Druck des Browsers.">
            <Printer size={14} aria-hidden /> Etikett
          </button>
        )}
        {v.may_package && (
          <button type="button" className="erp-actbtn erp-actbtn-neutral" disabled={busy} onClick={onPackage}
            data-tip="3D-Modell, Zeichnungen und Zuschnitte dieser Fassung als ZIP. Es wird nichts gesendet.">
            <Package size={14} aria-hidden /> Paket für Lieferant
          </button>
        )}
      </div>
    </div>
  );
}
