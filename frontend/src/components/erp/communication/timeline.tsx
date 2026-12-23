'use client';

import { useState, type ReactNode } from 'react';
import { Check, Clock, ExternalLink, FileCheck, Loader2, LockKeyhole, LockKeyholeOpen, Megaphone, MoreHorizontal, Newspaper, Paperclip, Reply, Undo2, type LucideIcon } from 'lucide-react';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { formatWhen, when, whenTime, whenTitle } from '@/lib/when';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { DraftSheet } from '@/components/erp/document-draft';
import { LockMark, LockPeople } from '@/components/erp/lock';
import type { Message } from '@/types';
import { DELIVERIES, ICON_BTN, Person, kindIcon } from '@/components/erp/communication/shared';
import { ErrorText } from '@/components/erp/hints';
import { SEP, joined } from '@/lib/words';

// ─── Eine Zeile im Verlauf ──────────────────────────────────────────────────
// Der Verlauf selbst – in Seiten, mit Dokumenten und Änderungen – ist `components/erp/history.tsx`.

/**
 * ►►► **Eine Zeile im Verlauf – für alles dieselbe** (Inhaber 23.12.2026). ◄◄◄ Symbol, was und wer, Stand, Uhrzeit; darunter,
 * was dazu gehört (`children`). Eine Nachricht, ein Dokument und eine Änderung unterscheiden sich nur in Symbol und Inhalt.
 */
export function Entry({ icon: Icon, tone, title, who, tip, right, time, timeTip, faded, todo, children }: {
  icon: LucideIcon;
  /** Die Farbe des Kästchens: Nachricht bläulich, Dokument hell, Änderung nur umrandet, überfällig rot. */
  tone: 'message' | 'document' | 'change' | 'over';
  title: ReactNode; who?: ReactNode; tip?: string; right?: ReactNode; time: string; timeTip?: string;
  faded?: boolean; todo?: string; children?: ReactNode;
}) {
  return (
    <div className="erp-ev ix-row" data-todo={todo} style={faded ? { opacity: 0.65 } : undefined}>
      <span className={`erp-ev-ic is-${tone}`} aria-hidden><Icon size={17} strokeWidth={1.75} /></span>
      <div className="erp-ev-t"><b>{title}</b>{who && <> <span data-tip={tip} data-tip-list={tip ? '' : undefined}>{who}</span></>}</div>
      <div className="erp-ev-r">{right}</div>
      <div className="erp-ev-time ix-tnum" data-tip={timeTip}>{time}</div>
      {children && <div className="erp-ev-b">{children}</div>}
    </div>
  );
}

/** Was im Text auf etwas zeigt: «Text <https://…>» (so schreibt Gmail einen Link als
 *  Klartext) · ein blosses `<https://…>` · eine Adresse (`https://…`, `www.…`) · eine
 *  E-Mail · eine 9-stellige Objektnummer. Als Ziel nur `http(s)` und `mailto`. */
const LINK = new RegExp([
  '(\\S+)[ \\t]*<((?:https?://|mailto:)[^>\\s]+)>',
  '<((?:https?://|mailto:)[^>\\s]+)>',
  '((?:https?://|www\\.)[^\\s<>]+)',
  '([\\w.+-]+@[\\w-]+(?:\\.[\\w-]+)+)',
  '\\b(\\d{9})\\b',
].join('|'), 'g');

function A({ href, children }: { href: string; children: ReactNode }) {
  return <a href={href} target="_blank" rel="noreferrer noopener"
    className="text-accent hover:underline" style={{ overflowWrap: 'anywhere' }}>{children}</a>;
}

/** Der Text mit klickbaren Links – der Verweis in spitzen Klammern verschwindet, das
 *  Wort davor wird der Link. Ein Satzzeichen am Ende gehört nicht zur Adresse. */
function linkify(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  for (const m of text.matchAll(LINK)) {
    const [all, word, wordUrl, bare, url, mail, nr] = m;
    const at = m.index ?? 0;
    out.push(text.slice(last, at));
    last = at + all.length;
    const k = at;
    if (word) out.push(<A key={k} href={wordUrl}>{word}</A>);
    else if (bare) out.push(<A key={k} href={bare}>{bare.replace(/^(https?:\/\/|mailto:)/, '').replace(/\/$/, '')}</A>);
    else if (url) {
      const tail = url.match(/[.,;:!?)\]]+$/)?.[0] ?? '';
      const core = url.slice(0, url.length - tail.length);
      out.push(<A key={k} href={core.startsWith('www.') ? `https://${core}` : core}>{core}</A>, tail);
    } else if (mail) out.push(<A key={k} href={`mailto:${mail}`}>{mail}</A>);
    else if (nr) out.push(<ObjId key={k} value={Number(nr)} mono={false} />);
  }
  out.push(text.slice(last));
  return out;
}

/** Wie ein Mensch im Verlauf heisst – mit Firma «Muster AG · Lea Muster», Firma zuerst.
 *  **Nur bei Externen**: dass ein Mitarbeiter zu uns gehört, ist klar. Nie eine nackte
 *  Adresse: die steht im Hover. */
function who(p: Person): string {
  return p.company && !p.staff ? `${p.company}${SEP}${p.name}` : p.name;
}

/** Der Absender – über das Postfach einer Gesellschaft «INEXXIO GmbH · Clemens Fritsche»
 *  (in wessen Namen, und wer es geschrieben hat), sonst wie jeder Mensch. */
function author(m: Message): string {
  const firm = m.ours && m.channel.mail ? m.channel.name : null;
  return firm ? `${firm}${SEP}${m.sender.name}` : who(m.sender);
}

/** Alles Genaue für den Hover – je Rolle ein Block, je Person Name und darunter ihre
 *  Adresse. Wer über ein Postfach schreibt oder in eines schreibt, steht mit dessen
 *  Adresse da: «INEXXIO GmbH · Clemens Fritsche / info@inexxio.com». */
function details(m: Message): string {
  const box = m.channel.mail ? m.channel.label : null;
  const block = (role: string, lines: string[]) => lines.length ? `${role}  ${lines.join('\n      ')}` : '';
  const person = (p: Person) => [who(p), p.email].filter(Boolean).join('\n      ');
  const from = m.ours && box ? [author(m), box].join('\n      ') : person(m.sender);
  const to = m.to.length ? m.to.map(person)
    : m.channel.mail ? [[m.channel.name, box].filter(Boolean).join('\n      ')] : [];
  return [
    block('Von', [from]), block('An', to), block('Cc', m.cc.map(person)),
    block('Bcc', m.bcc.length > 3 ? [`${m.bcc.length} Personen`] : m.bcc.map(person)),
    m.channel.outside ? '' : 'Intern – verlässt das Haus nicht',
  ].filter(Boolean).join('\n');
}

/** Was man mit einer Nachricht tun kann – beim Zeigen, an ihr selbst (`.ix-rowactions`): auf eine
 *  eigene antworten (an einer fremden steht «Antworten» mit Wort), ohne Antwort erledigen (nur eine offene), in Gmail öffnen. */
function MessageActions({ m, onReply, onDone, onLock, onRetract }: {
  m: Message; onReply?: (m: Message) => void; onDone?: (m: Message) => void;
  /** Das Schloss ändern – nur wer sie schrieb, und der Admin (`may_lock`). */
  onLock?: () => void;
  /** Eine Notiz zurücknehmen – nur wer sie schrieb, und der Admin (`may_retract`). */
  onRetract?: () => void;
}) {
  if (!onReply && !m.gmail_url && !onLock && !onRetract) return null;
  return (
    <span className="ix-rowactions" style={{ display: 'inline-flex', gap: 2, flex: 'none' }}>
      {onReply && m.ours && (
        <button type="button" style={ICON_BTN} onClick={() => onReply(m)}
          data-tip="Antworten" aria-label="Antworten"><Reply size={14} /></button>
      )}
      {onDone && m.open && (
        <button type="button" style={ICON_BTN} onClick={() => onDone(m)}
          data-tip="Erledigt ohne Antwort" aria-label="Erledigt ohne Antwort"><Check size={14} /></button>
      )}
      {onLock && (
        <button type="button" style={ICON_BTN} onClick={onLock}
          data-tip={m.viewers ? 'Wer sie sieht' : 'Vertraulich machen'} aria-label="Vertraulich">
          <LockKeyhole size={14} /></button>
      )}
      {onRetract && (
        <button type="button" style={ICON_BTN} onClick={onRetract}
          data-tip="Notiz zurücknehmen" aria-label="Notiz zurücknehmen"><Undo2 size={14} /></button>
      )}
      {m.gmail_url && (
        <a href={m.gmail_url} target="_blank" rel="noreferrer" style={ICON_BTN}
          data-tip="In Gmail öffnen" aria-label="In Gmail öffnen"><ExternalLink size={14} /></a>
      )}
    </span>
  );
}

/** ►►► **Was unter der Nachricht stand – zugeklappt, wie in Gmail** («···»): die Signatur des
 *  Absenders und das Zitat (bei einer Weiterleitung die eigentliche Sache, `messages.quote`).
 *  Nichts davon geht verloren; der Verlauf zeigt nur das Wesentliche zuerst. ◄◄◄ */
function Folded({ signature, quote }: { signature?: string | null; quote?: string | null }) {
  const [open, setOpen] = useState(false);
  const what = quote ? 'zitierten Text' : 'Signatur';
  return (
    <div style={{ marginTop: 4 }}>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open}
        data-tip={open ? `${what[0].toUpperCase()}${what.slice(1)} ausblenden` : `${what[0].toUpperCase()}${what.slice(1)} anzeigen`}
        aria-label={open ? `${what} ausblenden` : `${what} anzeigen`}
        style={{ border: 0, borderRadius: 'var(--r)', background: 'var(--bg-3)', height: 14, padding: '0 6px',
          display: 'inline-flex', alignItems: 'center', cursor: 'pointer', color: 'var(--fg-3)' }}>
        <MoreHorizontal size={14} />
      </button>
      {open && signature && <div style={{ color: 'var(--fg-3)', fontSize: 13, whiteSpace: 'pre-wrap',
        overflowWrap: 'anywhere', marginTop: 4 }}>{linkify(signature)}</div>}
      {open && quote && <div style={{ color: 'var(--fg-3)', fontSize: 13, whiteSpace: 'pre-wrap',
        overflowWrap: 'anywhere', marginTop: 6, paddingLeft: 10, borderLeft: '2px solid var(--border-1)' }}>
        {linkify(quote)}</div>}
    </div>
  );
}

/** Wie lange etwas wartet – «seit 3 Std. offen» / «seit 3 Std. überfällig». */
function stateText(m: Message): string {
  return `${sinceWord(formatWhen(m.at).text)} ${m.overdue ? 'überfällig' : 'offen'}`;
}

/** Wie lange eine Nachricht wartet – ein Etikett mit Wort: gelb wartet, rot überfällig. Ohne offene Frage steht nichts da. */
function OpenMark({ m }: { m: Message }) {
  return (
    <span className="erp-ev-state" data-tip={stateText(m)}
      style={{ background: m.overdue ? 'var(--danger-bg)' : 'var(--warning-bg)', color: m.overdue ? 'var(--danger)' : 'var(--warning)' }}>
      {m.overdue ? 'überfällig' : 'offen'}</span>
  );
}

/** So lang steht ein Text ganz da – ein längerer klappt auf («Ganz lesen»), damit der Verlauf ein Überblick bleibt. */
const LONG = 700;
const LINES = 10;

function Body({ text, mentions }: { text: string; mentions: Person[] }) {
  const [open, setOpen] = useState(false);
  const long = text.length > LONG || text.split('\n').length > LINES;
  return (
    <>
      <div className={long && !open ? 'erp-ev-text is-cut' : 'erp-ev-text'}>
        {mentions.length > 0 && <span style={{ fontWeight: 600, color: 'var(--accent)' }}>
          {mentions.map((p) => `@${p.name}`).join(' ')}{' '}</span>}
        {linkify(text)}
      </div>
      {long && <button type="button" className="erp-linkbtn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Weniger' : 'Ganz lesen'}</button>}
    </>
  );
}

/** ►► **Was die Nachricht sonst noch betrifft** – die anderen Datensätze unter «Betrifft», je ein Klick dorthin.
 *  Der, an dem man steht, sagt es schon; eine Person, die beteiligt ist, auch. ◄◄ */
export function othersOf(m: Message, at: number): Person[] {
  const party = new Set([at, m.sender.object_id, ...[...m.to, ...m.cc, ...m.bcc].map((p) => p.object_id)]);
  return m.about.filter((p) => !party.has(p.object_id));
}

function Concerns({ m, at }: { m: Message; at: number }) {
  const others = othersOf(m, at);
  if (!others.length) return null;
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '2px 8px', marginTop: 4, fontSize: 12, color: 'var(--fg-3)' }}>
      Betrifft {others.map((p) => (
        <span key={p.object_id} style={{ display: 'inline-flex', gap: 4, minWidth: 0, maxWidth: '100%' }}>
          <ObjId value={p.object_id} /><span className="truncate">{p.name}</span></span>
      ))}
    </div>
  );
}

/** Zurücknehmen fragt einmal nach – die Notiz steht danach nirgends mehr. */
function Retract({ m, onClose }: { m: Message; onClose: () => void }) {
  const { busy, error, run } = useAction('Die Notiz liess sich nicht zurücknehmen.');
  const style = { ...ICON_BTN, width: 'auto', padding: '0 6px', minHeight: 28, alignItems: 'center' } as const;
  return (
    <div style={{ marginTop: 6, paddingTop: 6, borderTop: '1px solid var(--border-1)', fontSize: 12 }}>
      <button type="button" disabled={busy} style={{ ...style, color: 'var(--danger)', fontWeight: 600 }}
        onClick={() => void run(() => api.retractMessage(m.id))}>Zurücknehmen</button>
      <button type="button" style={style} onClick={onClose}>Behalten</button>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** Was über der Nachricht steht: der Betreff, sonst was sie ist – ein Anruf sagt seine Richtung. */
function titleOf(m: Message): string {
  const call = m.channel.kind === 'phone' ? (m.ours ? 'Ausgehender Anruf' : 'Eingehender Anruf') : null;
  if (call) return m.topic ? `${call}: ${m.topic}` : call;
  return m.topic || (m.channel.kind === 'note' ? 'Notiz' : 'Nachricht');
}

/** ►►► **Eine Nachricht im Verlauf** – Mail, Anruf, Intern, Notiz: dieselbe Zeile (`Entry`), der Text darunter in einer Fläche;
 *  bläulich, was von uns hinausging. ◄◄◄ */
export function MessageRow({ m, at, mirror, onReply, onDone }: {
  m: Message; mirror: boolean;
  /** Der Datensatz, in dessen Verlauf sie steht. */
  at: number;
  onReply?: (m: Message) => void; onDone?: (m: Message) => void;
}) {
  // Wer ausser dem einen Empfänger dabei war – das «Cc», kurz; alles Genaue im Hover.
  const group = m.delivery === 'mail' ? null
    : `${DELIVERIES.find((d) => d.key === m.delivery)?.label ?? m.delivery}${m.recipients > 1 ? ` an ${m.recipients}` : ''}`;
  const icon = m.delivery === 'newsletter' ? Newspaper : group || m.bcc.length > 2 ? Megaphone : kindIcon(m.channel.kind);
  const cc = group ?? (!m.channel.outside ? null
    : m.cc.length ? `Cc ${m.cc.map(who).join(', ')}` : m.to.length > 1 ? `an ${m.to.length}` : null);
  // ►►► Intern stehen die Empfänger VORNE im Text – «@Monika Fritsche …». Sie kommen aus dem
  // «An», nicht aus dem Text: wer gefragt ist, sieht man, ohne zu zeigen. ◄◄◄
  const mentions = !m.channel.outside ? [...m.to, ...m.cc] : [];
  const [locking, setLocking] = useState(false);
  const [retracting, setRetracting] = useState(false);
  const open = !mirror && m.open;
  return (
    <Entry icon={icon} tone={open && m.overdue ? 'over' : 'message'} title={titleOf(m)} who={joined([author(m), cc])} tip={details(m)}
      todo={`message:${m.id}`} faded={m.planned}
      time={m.planned ? when(m.at) : whenTime(m.at)} timeTip={whenTitle(m.at)}
      right={<>
        <MessageActions m={m} onReply={onReply} onDone={onDone}
          onLock={m.may_lock ? () => setLocking((v) => !v) : undefined}
          onRetract={m.may_retract ? () => setRetracting((v) => !v) : undefined} />
        {m.viewers && <LockMark viewers={m.viewers} size={14} />}
        {open && <OpenMark m={m} />}
      </>}>
      <div className={m.ours && m.channel.outside ? 'erp-ev-box is-ours' : 'erp-ev-box'}>
        {m.body ? <Body text={m.body} mentions={mentions} />
          : !m.channel.outside && <span style={{ color: 'var(--fg-3)', fontStyle: 'italic' }}>Erledigt ohne Antwort</span>}
        {(m.signature || m.quote) && <Folded signature={m.signature} quote={m.quote} />}
        <Concerns m={m} at={at} />
        <MailFoot m={m} />
        {onReply && !m.ours && (
          <button type="button" className="erp-linkbtn erp-ev-reply" onClick={() => onReply(m)}><Reply size={15} aria-hidden />Antworten</button>)}
        {retracting && <Retract m={m} onClose={() => setRetracting(false)} />}
        {locking && <LockEdit m={m} onClose={() => setLocking(false)} />}
      </div>
    </Entry>
  );
}

/** ►►► **Das Schloss an einer Nachricht ändern** – wer sie sieht; jede Änderung gilt sofort
 *  (und steht im Log). «Für alle öffnen» nimmt das Schloss weg. ◄◄◄ */
function LockEdit({ m, onClose }: { m: Message; onClose: () => void }) {
  const { busy, error, run } = useAction('Das Schloss liess sich nicht ändern.');
  const save = (ids: number[] | null) => void run(() => api.setMessageViewers(m.id, ids))
    .then((out) => { if (out && !out.viewers) onClose(); });
  // Wer sie schrieb, bleibt darin (der Dienst setzt es ohnehin wieder ein).
  const creator = m.viewers?.some((v) => v.object_id === m.sender.object_id) ? m.sender.object_id : null;
  return (
    <div style={{ marginTop: 6, paddingTop: 6, borderTop: '1px solid var(--border-1)', fontSize: 12 }}>
      {m.viewers ? (
        <>
          <LockPeople value={m.viewers} creator={creator}
            onChange={(v) => save(v.map((p) => p.object_id))} />
          <button type="button" disabled={busy} onClick={() => save(null)}
            style={{ ...ICON_BTN, width: 'auto', padding: '0 6px', gap: 4, marginTop: 4 }}>
            <LockKeyholeOpen size={13} />Für alle öffnen</button>
        </>
      ) : (
        <button type="button" disabled={busy} onClick={() => save([])}
          style={{ ...ICON_BTN, width: 'auto', padding: '0 6px', gap: 4 }}>
          <LockKeyhole size={13} />Vertraulich – nur ich (und der Admin)</button>
      )}
      {error && <div style={{ color: 'var(--danger)', marginTop: 4 }}>{error}</div>}
    </div>
  );
}

/** Was an einer Mail hängt: Anhänge, ob sie noch hinaus muss – und ob sie nicht hinausging
 *  («Neu senden»). Steht nichts davon an, steht hier nichts.
 *
 *  ►►► **Ein Anhang öffnet den Entwurf eines Dokuments** – dasselbe Interface wie überall
 *  (Regel: eine Ablage). Gibt es die Datei schon als Dokument, sagt es der Entwurf und öffnet
 *  das vorhandene. Der Absender ist der Hinweis für die Zuordnung. ◄◄◄ */
function MailFoot({ m }: { m: Message }) {
  const files = m.attachments ?? [];
  const nav = useErpNav();
  const [draft, setDraft] = useState<{ file: File; index: number } | null>(null);
  const [loading, setLoading] = useState<number | null>(null);
  const [error, setError] = useState('');
  const again = useAction('Konnte nicht neu gesendet werden.');
  if (!files.length && !m.pending && !m.failed && !m.undelivered) return null;
  const open = async (i: number, name: string) => {
    setError('');
    setLoading(i);
    try { setDraft({ file: await api.messageAttachment(m.id, i, name), index: i }); }
    catch (e) { setError((e as Error).message); }
    finally { setLoading(null); }
  };
  const form = files.some((f) => f.url);
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6, marginTop: 8,
      fontSize: 12, color: 'var(--fg-3)' }}>
      {files.map((f, i) => f.document_object_id ? (
        // Schon ein Dokument (aus dieser Mail freigegeben): das Dokument statt des Anhangs.
        <button key={i} type="button" onClick={() => nav?.(f.document_object_id!)}
          data-tip={`Schon abgelegt: ${f.name}`}
          style={{ display: 'inline-flex', alignItems: 'center', gap: 4, maxWidth: '100%', border: 0,
                   padding: '2px 8px', borderRadius: 'var(--r)', background: 'var(--bg-3)', color: 'var(--fg-1)',
                   font: 'inherit', cursor: 'pointer' }}>
          <FileCheck size={12} style={{ flex: 'none', color: 'var(--success)' }} />
          <ObjId value={f.document_object_id} still style={{ flex: 'none' }} />
          <span className="truncate">{f.document_name}</span>
        </button>
      ) : (
        <button key={i} type="button" onClick={() => void open(i, f.name)} disabled={loading != null}
          data-tip="Als Dokument öffnen"
          style={{ display: 'inline-flex', alignItems: 'center', gap: 4, maxWidth: '100%', border: 0,
                   padding: '2px 8px', borderRadius: 'var(--r)', background: 'var(--bg-3)', color: 'inherit',
                   font: 'inherit', cursor: 'pointer' }}>
          {loading === i ? <Loader2 size={12} className="animate-spin" style={{ flex: 'none' }} />
            : <Paperclip size={12} style={{ flex: 'none' }} />}
          <span className="truncate">{f.name}</span>
        </button>
      ))}
      {m.pending && <span>{m.planned ? 'wird zum Zeitpunkt gesendet' : 'wartet auf Versand'}</span>}
      {m.failed && (
        <>
          <span style={{ color: 'var(--danger)', fontWeight: 600 }}
            data-tip="Gmail hat sie mehrmals abgewiesen – der Grund steht als interne Nachricht im Verlauf">
            nicht gesendet</span>
          <button type="button" disabled={again.busy} onClick={() => void again.run(() => api.resendMessage(m.id))}
            style={{ border: 0, padding: '2px 8px', borderRadius: 'var(--r)', background: 'var(--bg-3)',
                     color: 'var(--fg-1)', font: 'inherit', cursor: 'pointer' }}>Neu senden</button>
        </>
      )}
      {m.undelivered && (
        <span style={{ color: 'var(--danger)', fontWeight: 600 }}
          data-tip={`Ein Rückläufer kam zurück: ${m.undelivered}`}>nicht zugestellt</span>
      )}
      {(error || again.error) && <ErrorText msg={(error || again.error)!} />}
      {draft && (
        <DraftSheet onCancel={() => setDraft(null)}
          seed={{ files: [draft.file], source: form ? 'form' : 'mail', sender: m.sender.object_id,
                  origin: { message: m.id, index: draft.index }, viewers: m.viewers ?? null,
                  from: `${form ? 'Aus der Anfrage' : 'Aus der Mail'} von ${m.sender.name}${SEP}${draft.file.name}` }}
          onOpen={(id) => { setDraft(null); nav?.(id); }}
          onFiled={(doc) => { setDraft(null); nav?.(doc.object_id); }} />
      )}
    </div>
  );
}

/** «vor 3 Stunden» → «seit 3 Stunden»: die Zeit zuerst, dann der Zustand. */
function sinceWord(text: string): string {
  return text.startsWith('vor ') ? `seit ${text.slice(4)}` : text;
}

/** ►►► **Die Mail, die gleich hinausgeht** – blass zuoberst im Verlauf, mit Uhr und
 *  «Rückgängig». Nach drei Sekunden ist sie eine gewöhnliche Nachricht. ◄◄◄ */
export type Sending = { topic: string; body: string; to: string; left: number; undo: () => void;
  /** Wie es dasteht: eine Mail hellblau, intern grau – wie die Nachricht danach. */
  internal: boolean; verb: string };

export function SendingRow({ s }: { s: Sending }) {
  return (
    <Entry icon={Clock} tone="message" title={s.topic || 'Nachricht'} who={s.to ? `an ${s.to}` : undefined} faded
      time={`${s.left} s`} right={<>{s.verb}
        <button type="button" className="erp-linkbtn" onClick={s.undo}>Rückgängig</button></>}>
      <div className={s.internal ? 'erp-ev-box' : 'erp-ev-box is-ours'}><div className="erp-ev-text">{s.body}</div></div>
    </Entry>
  );
}
