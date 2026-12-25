'use client';

import { useState } from 'react';
import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { Copy, ExternalLink, Inbox, Loader2, Paperclip } from 'lucide-react';
import { api } from '@/lib/api';
import { notify } from '@/lib/notice';
import { qk } from '@/lib/queries';
import { useMe } from '@/lib/use-me';
import { useAction } from '@/lib/use-action';
import { when } from '@/lib/when';
import { SEP } from '@/lib/words';
import { Card } from '@/components/erp/detail-frame';
import { DraftSheet } from '@/components/erp/document-draft';
import { MoreButton } from '@/components/erp/fields';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { Original } from '@/components/erp/communication/original';
import { useErpNav } from '@/components/erp/obj-id';
import type { RestDetail, RestMail } from '@/types';

/**
 * ►►► **«Übrige Mails»** (U86) – was im Postfach liegt und nicht im ERP steht: Newsletter, Anmelde-Mails, Spam. ◄◄◄
 *
 * Gelesen im Augenblick aus Gmail, **nichts davon wird gespeichert** und die KI liest es nie. Zugeklappt, bis jemand
 * nachsieht, und ohne Zähler: hier wartet nichts. Ins ERP kommt eine Mail erst mit «Ins ERP holen».
 * Das eigene Postfach steht an der eigenen Person, das des Hauses an der Gesellschaft; wer lesen darf, sagt der Server
 * (`may_read`).
 */
export function RestMails({ of }: { of: { person: number } | { company: number } }) {
  const id = 'person' in of ? of.person : of.company;
  const [open, setOpen] = useState(false);
  const boxes = useQuery({ queryKey: qk.mailboxes(id), queryFn: ({ signal }) => api.mailboxes(of, { signal }), meta: { what: 'Postfach' } }).data;
  const box = boxes?.find((b) => b.may_read);
  if (!box) return null;
  return (
    <Card title="Übrige Mails" icon={Inbox} wide
      info="Was in Gmail liegt und nicht im ERP steht: Newsletter, Anmelde-Mails, Spam. Hier gelesen, nichts davon gespeichert."
      right={<button type="button" className="erp-linkbtn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Zuklappen' : 'Ansehen'}</button>}>
      {open ? <RestList channel={box.channel} /> : <Quiet>{`Alles andere aus ${box.address}`}</Quiet>}
    </Card>
  );
}

function RestList({ channel }: { channel: string }) {
  const [spam, setSpam] = useState(false);
  const [typed, setTyped] = useState('');
  // Gesucht wird in Gmail – erst mit Enter, nicht bei jedem Buchstaben.
  const [q, setQ] = useState('');
  const [open, setOpen] = useState<string | null>(null);
  const list = useInfiniteQuery({
    queryKey: qk.rest(channel, spam, q),
    queryFn: ({ pageParam, signal }) => api.restMails(channel, { spam, q, page: pageParam }, { signal }),
    initialPageParam: undefined as string | undefined, getNextPageParam: (last) => last.next ?? undefined,
    retry: false, meta: { what: 'Übrige Mails' },
  });
  const mails = list.data?.pages.flatMap((p) => p.mails) ?? [];
  return (
    <div className="erp-rest">
      <form className="erp-rest-top" role="search" onSubmit={(e) => { e.preventDefault(); setQ(typed.trim()); setOpen(null); }}>
        <input value={typed} onChange={(e) => { setTyped(e.target.value); if (!e.target.value) setQ(''); }} type="search" enterKeyHint="search"
          placeholder="In Gmail suchen, dann Enter" aria-label="Übrige Mails durchsuchen" />
        <div className="erp-fil" role="group" aria-label="Welche Mails">
          {[false, true].map((s) => (
            <button key={String(s)} type="button" aria-pressed={spam === s} onClick={() => { setSpam(s); setOpen(null); }}>{s ? 'Spam' : 'Übrige'}</button>
          ))}
        </div>
      </form>
      {list.error ? <ErrorText msg={list.error.message} />
        : !list.data ? <Skeleton rows={4} label="Übrige Mails werden geladen" />
          : !mails.length && !list.hasNextPage ? <Quiet>{q ? 'Nichts gefunden.' : 'Hier liegt nichts.'}</Quiet>
            : <ul className="erp-rest-list">
              {mails.map((m) => (
                <li key={m.id}>
                  <RestRow m={m} open={open === m.id} onToggle={() => setOpen(open === m.id ? null : m.id)} />
                  {open === m.id && <RestOpen channel={channel} m={m} onGone={() => setOpen(null)} />}
                </li>
              ))}
            </ul>}
      {list.hasNextPage && <MoreButton noun="Weitere" busy={list.isFetchingNextPage} onMore={() => void list.fetchNextPage()} />}
    </div>
  );
}

function RestRow({ m, open, onToggle }: { m: RestMail; open: boolean; onToggle: () => void }) {
  return (
    <button type="button" className="erp-rest-row" aria-expanded={open} onClick={onToggle}>
      <b className="truncate">{m.subject || 'Ohne Betreff'}</b>
      <span className="erp-lab">{when(m.at)}</span>
      <span className="truncate">{m.sender || m.address}{!open && m.snippet && `${SEP}${m.snippet}`}</span>
    </button>
  );
}

/** Eine geöffnete Mail: Text, Codes, Knöpfe, Anhänge – und was mit ihr und ihrem Absender geschieht. */
function RestOpen({ channel, m, onGone }: { channel: string; m: RestMail; onGone: () => void }) {
  const q = useQuery({ queryKey: qk.restMail(channel, m.id), queryFn: ({ signal }) => api.restMail(channel, m.id, { signal }),
    retry: false, meta: { what: 'Mail' } });
  if (q.error) return <ErrorText msg={q.error.message} />;
  if (!q.data) return <Skeleton lines={4} label="Mail wird geladen" />;
  const d = q.data;
  return (
    <div className="erp-ev-box erp-rest-open">
      <span className="erp-lab">{`Von ${d.address}${d.to ? `${SEP}an ${d.to}` : ''}`}</span>
      {d.codes.length > 0 && <div className="erp-rest-chips">{d.codes.map((c) => <Code key={c} code={c} />)}</div>}
      {/* Links stehen nur als Knöpfe mit ihrem Ziel, nie im Text: so sieht man vor dem Klick, wohin es geht. */}
      <div className="erp-ev-text erp-rest-text">{d.body || 'Diese Mail hat keinen Text.'}</div>
      {!d.spam && d.links.length > 0 && (
        <div className="erp-rest-chips">
          {d.links.map((l, i) => (
            <a key={i} href={l.url} target="_blank" rel="noreferrer noopener" className="erp-rest-chip" data-tip={l.url}>
              <ExternalLink size={13} aria-hidden /><span className="truncate">{l.text || 'Öffnen'}</span>
              <span className="erp-lab">{l.host}</span></a>
          ))}
        </div>
      )}
      {!d.spam && <Attached channel={channel} d={d} />}
      {d.spam && <span className="erp-lab">Spam: gezeigt wird nur der Text, ohne Links, Bilder und Anhänge.</span>}
      <Decide channel={channel} d={d} onGone={onGone} />
    </div>
  );
}

function Code({ code }: { code: string }) {
  const [done, setDone] = useState(false);
  const copy = () => void navigator.clipboard.writeText(code).then(() => setDone(true), () => setDone(false));
  return (
    <button type="button" className="erp-rest-chip" onClick={copy} aria-label={`Code ${code} kopieren`}>
      <Copy size={13} aria-hidden /><b className="num">{code}</b><span className="erp-lab" aria-live="polite">{done ? 'kopiert' : 'kopieren'}</span>
    </button>
  );
}

/** Ein Anhang öffnet den Entwurf eines Dokuments, mit dem Schloss auf mich: die Mail sah bisher auch niemand sonst. */
function Attached({ channel, d }: { channel: string; d: RestDetail }) {
  const me = useMe();
  const nav = useErpNav();
  const { busy, error, run } = useAction('Der Anhang liess sich nicht laden.');
  const [file, setFile] = useState<File | null>(null);
  if (!d.attachments.length) return null;
  return (
    <div className="erp-rest-chips">
      {d.attachments.map((f, i) => (
        <button key={i} type="button" className="erp-rest-chip" disabled={busy || !me} data-tip="Als Dokument ablegen"
          onClick={() => void run(() => api.restAttachment(channel, d.id, i, f.name)).then((x) => { if (x) setFile(x); })}>
          {busy ? <Loader2 size={13} className="animate-spin" aria-hidden /> : <Paperclip size={13} aria-hidden />}
          <span className="truncate">{f.name}</span>
        </button>
      ))}
      {error && <ErrorText msg={error} />}
      {file && me && (
        <DraftSheet onCancel={() => setFile(null)} onFiled={() => setFile(null)} onOpen={(nr) => { setFile(null); nav?.(nr); }}
          seed={{ files: [file], source: 'mail', from: `Aus der Mail von ${d.sender || d.address}${SEP}${file.name}`, viewers: [me] }} />
      )}
    </div>
  );
}

/** ►► **Was mit der Mail und ihrem Absender geschieht** – holen (einmal oder künftig immer) oder nie; eine getroffene Wahl
 *  steht da und lässt sich zurücknehmen. ◄◄ */
function Decide({ channel, d, onGone }: { channel: string; d: RestDetail; onGone: () => void }) {
  const nav = useErpNav();
  const [original, setOriginal] = useState(false);
  const { busy, error, run } = useAction('Das ging gerade nicht.');
  const take = (always: boolean) => void run(() => api.takeRest(channel, d.id, always)).then((out) => {
    if (!out) return;
    onGone();
    notify(always ? `Im ERP. Mails von ${d.address} kommen künftig von selbst.` : 'Im ERP.', Date.now(), { tone: 'info' });
    nav?.(out.object_id, `message:${out.message_id}`);
  });
  const sender = (keep: boolean | null) => void run(() => api.decideSender(channel, d.address, keep));
  return (
    <>
      {d.keep != null && (
        <span className="erp-lab">{d.keep ? 'Dieser Absender kommt künftig immer ins ERP. ' : 'Dieser Absender kommt nie ins ERP. '}
          <button type="button" className="erp-linkbtn" disabled={busy} onClick={() => sender(null)}>Zurücknehmen</button></span>
      )}
      <div className="erp-ev-acts">
        <button type="button" className="erp-linkbtn" disabled={busy} onClick={() => take(false)}>Ins ERP holen</button>
        {d.keep !== true && <button type="button" className="erp-linkbtn" disabled={busy} onClick={() => take(true)}
          data-tip={`Diese Mail holen, und von ${d.address} künftig jede`}>Künftig immer ins ERP</button>}
        {d.keep !== false && <button type="button" className="erp-linkbtn" disabled={busy} onClick={() => sender(false)}
          data-tip={`Von ${d.address} kommt nie etwas ins ERP`}>Nie ins ERP</button>}
        {!d.spam && <button type="button" className="erp-linkbtn" onClick={() => setOriginal(true)}>Original ansehen</button>}
      </div>
      {error && <ErrorText msg={error} />}
      {original && <Original id={`${channel}-${d.id}`} load={(pictures) => api.restOriginal(channel, d.id, pictures)} onClose={() => setOriginal(false)} />}
    </>
  );
}
