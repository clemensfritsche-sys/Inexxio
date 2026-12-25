'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Clock, ExternalLink, FileCheck, FileText, Loader2, LockKeyhole, MailOpen, MailX, Megaphone, MoreHorizontal, Newspaper, Paperclip, Reply, Undo2, type LucideIcon } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { formatWhen, when, whenTime, whenTitle } from '@/lib/when';
import { ObjId, useErpNav } from '@/components/erp/obj-id';
import { DraftSheet } from '@/components/erp/document-draft';
import { LockPeople, OpenForAll } from '@/components/erp/lock';
import { MailSign, SignBadge } from '@/components/erp/communication/sign';
import type { Sign } from '@/lib/mail-sign';
import { Original } from '@/components/erp/communication/original';
import type { Message } from '@/types';
import { DELIVERIES, ICON_BTN, Person, kindIcon } from '@/components/erp/communication/shared';
import { ErrorText } from '@/components/erp/hints';
import { SEP, joined } from '@/lib/words';
import { useCapture } from '@/components/erp/capture/capture-context';

// ─── Eine Zeile im Verlauf ──────────────────────────────────────────────────
// Der Verlauf selbst – in Seiten, mit Dokumenten und Änderungen – ist `components/erp/history.tsx`.

/**
 * ►►► **Eine Zeile im Verlauf – für alles dieselbe** (Inhaber 23.12.2026). ◄◄◄ Symbol, was und wer, Stand, Uhrzeit; darunter,
 * was dazu gehört (`children`). Eine Nachricht, ein Dokument und eine Änderung unterscheiden sich nur in Symbol und Inhalt.
 */
export function Entry({ icon: Icon, tone, sign, title, who, tip, right, time, timeTip, faded, todo, children }: {
  icon: LucideIcon;
  /** Die Farbe des Kästchens: Nachricht bläulich, Dokument hell, Änderung nur umrandet, überfällig rot. */
  tone: 'message' | 'document' | 'change' | 'over';
  /** Wer es sieht, wenn nicht alle – vor dem Titel (`sign.MailSign`). */
  sign?: ReactNode;
  title: ReactNode; who?: ReactNode; tip?: string; right?: ReactNode; time: string; timeTip?: string;
  faded?: boolean; todo?: string; children?: ReactNode;
}) {
  return (
    <div className="erp-ev ix-row" data-todo={todo} style={faded ? { opacity: 0.65 } : undefined}>
      <span className={`erp-ev-ic is-${tone}`} aria-hidden><Icon size={17} strokeWidth={1.75} /></span>
      <div className="erp-ev-t">{sign}<b>{title}</b>{who && <> <span data-tip={tip} data-tip-list={tip ? '' : undefined}>{who}</span></>}</div>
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
export function linkify(text: string): ReactNode[] {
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
    else if (nr) out.push(<ObjId key={k} value={Number(nr)} />);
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

/** Der Absender – über das Postfach einer Gesellschaft «INEXXIO GmbH | Lea Muster»
 *  (in wessen Namen, und wer es geschrieben hat), sonst wie jeder Mensch. */
function author(m: Message): string {
  const firm = m.ours && m.channel.mail && !m.channel.personal ? m.channel.name : null;
  return firm ? `${firm}${SEP}${m.sender.name}` : who(m.sender);
}

/** ►► **Wer an wen, mit Adressen** – je Rolle ihre Personen; das Haus steht mit der Adresse seines Postfachs da: im «An»,
 *  wenn die Mail an es ging, sonst im «Cc». ◄◄ */
type Line = { name: string; address?: string | null };
function parties(m: Message): { role: string; of: Line[] }[] {
  const box = m.channel.mail ? m.channel.label : null;
  const person = (p: Person): Line => ({ name: who(p), address: p.email });
  const house: Line[] = m.channel.mail && !m.channel.personal && !m.ours ? [{ name: m.channel.name ?? 'Gesellschaft', address: box }] : [];
  const toHouse = m.to_house || !m.to.length;
  return [
    { role: 'Von', of: [m.ours && box ? { name: author(m), address: box } : person(m.sender)] },
    { role: 'An', of: [...(toHouse ? house : []), ...m.to.map(person)] },
    { role: 'Cc', of: [...(toHouse ? [] : house), ...m.cc.map(person)] },
    { role: 'Bcc', of: m.bcc.length > 3 ? [{ name: `${m.bcc.length} Personen` }] : m.bcc.map(person) },
  ].filter((x) => x.of.length);
}

/** Dasselbe im Hover – je Rolle ein Block, je Person Name und darunter ihre Adresse. */
function details(m: Message): string {
  return [...parties(m).map(({ role, of }) => `${role}  ${of.flatMap((l) => [l.name, l.address]).filter(Boolean).join('\n      ')}`),
    ...(m.channel.outside ? [] : ['Intern – verlässt das Haus nicht'])].join('\n');
}

/** Dasselbe aufgeklappt – ein Klick (am Handy ein Tipp) auf den Absender. */
function Parties({ m }: { m: Message }) {
  return (
    <dl className="erp-parties">
      {parties(m).map(({ role, of }) => (
        <div key={role}><dt>{role}</dt>
          <dd>{of.map((l, i) => <span key={i}>{l.name}{l.address && <> <span className="erp-parties-a">{l.address}</span></>}</span>)}</dd></div>
      ))}
    </dl>
  );
}

/** Was man mit einer Nachricht tun kann – beim Zeigen, an ihr selbst (`.ix-rowactions`): auf eine
 *  eigene antworten (an einer fremden steht «Antworten» mit Wort), das Original ansehen, aus dem ERP nehmen, in Gmail öffnen. */
function MessageActions({ m, onReply, onLock, onRetract, onOriginal, onDismiss }: {
  m: Message; onReply?: (m: Message) => void;
  /** Die Mail, wie sie kam. */
  onOriginal?: () => void;
  /** «Gehört nicht ins ERP» – nur, wer es darf (`may_dismiss`). */
  onDismiss?: () => void;
  /** Vertraulich machen – nur wer sie schrieb, und der Admin (`may_lock`); trägt sie schon ein Zeichen, ist das der Knopf. */
  onLock?: () => void;
  /** Eine Notiz zurücknehmen – nur wer sie schrieb, und der Admin (`may_retract`). */
  onRetract?: () => void;
}) {
  if (!onReply && !m.gmail_url && !onLock && !onRetract && !onOriginal && !onDismiss) return null;
  return (
    <span className="ix-rowactions" style={{ display: 'inline-flex', gap: 2, flex: 'none' }}>
      {onReply && m.ours && (
        <button type="button" style={ICON_BTN} onClick={() => onReply(m)}
          data-tip="Antworten" aria-label="Antworten"><Reply size={14} /></button>
      )}
      {onOriginal && (
        <button type="button" style={ICON_BTN} onClick={onOriginal}
          data-tip="Original ansehen" aria-label="Original ansehen"><MailOpen size={14} /></button>
      )}
      {onLock && (
        <button type="button" style={ICON_BTN} onClick={onLock}
          data-tip="Vertraulich machen" aria-label="Vertraulich machen">
          <LockKeyhole size={14} /></button>
      )}
      {onRetract && (
        <button type="button" style={ICON_BTN} onClick={onRetract}
          data-tip="Notiz zurücknehmen" aria-label="Notiz zurücknehmen"><Undo2 size={14} /></button>
      )}
      {onDismiss && (
        <button type="button" style={ICON_BTN} onClick={onDismiss}
          data-tip={'Gehört nicht ins ERP\nNimmt die Mail aus dem ERP. In Gmail bleibt sie.'} data-tip-list="" aria-label="Gehört nicht ins ERP: aus dem ERP nehmen"><MailX size={14} /></button>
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

/** So viel Text steht da – ein längerer klappt auf («Ganz lesen»), damit der Verlauf ein Überblick bleibt. Was auf eine
 *  Antwort wartet, zeigt mehr. */
const SHOWN = { open: { chars: 700, lines: 10 }, rest: { chars: 350, lines: 5 } } as const;

function Body({ text, mentions, waits }: { text: string; mentions: Person[]; waits: boolean }) {
  const [open, setOpen] = useState(false);
  const most = SHOWN[waits ? 'open' : 'rest'];
  const long = text.length > most.chars || text.split('\n').length > most.lines;
  return (
    <>
      <div className={`erp-ev-text${long && !open ? (waits ? ' is-cut is-open' : ' is-cut') : ''}`}>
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

/** ►► **Eine Frage unter der Nachricht** – ein Satz, was danach gilt, dann die Wahlen als Worte. ◄◄ */
function Ask({ text, error, children }: { text: string; error?: string | null; children: ReactNode }) {
  return (
    <div className="erp-ask">
      <span>{text}</span>
      <div>{children}</div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}

/** ►►► **«Für alle öffnen»** (U86) – an einer persönlichen Mail: nur diese oder das ganze Gespräch. Danach steht sie überall
 *  wie jede andere. ◄◄◄ */
function OpenUp({ m, onClose }: { m: Message; onClose: () => void }) {
  const { busy, error, run } = useAction('Die Mail liess sich nicht öffnen.');
  const open = (whole: boolean) => void run(() => api.openMessage(m.id, whole)).then((out) => { if (out) onClose(); });
  return (
    <Ask error={error} text="Für alle öffnen? Danach sehen es alle im ERP: im Verlauf, in der Suche, in den Aufgaben, mit den Anhängen, und die KI liest es mit.">
      <button type="button" className="erp-linkbtn" disabled={busy} onClick={() => open(false)}>Nur diese Mail</button>
      <button type="button" className="erp-linkbtn" disabled={busy} onClick={() => open(true)}
        data-tip="Jede persönliche Mail desselben Betreffs mit denselben Personen">Ganzes Gespräch</button>
      <button type="button" className="erp-linkbtn is-quiet" onClick={onClose}>Abbrechen</button>
    </Ask>
  );
}

/** **«Gehört nicht ins ERP»** – die Mail verschwindet hier (eine persönliche nur für mich), in Gmail bleibt sie; auf Wunsch
 *  kommt der Absender nie mehr. */
function Dismiss({ m, onClose }: { m: Message; onClose: () => void }) {
  const { busy, error, run } = useAction('Die Mail liess sich nicht aus dem ERP nehmen.');
  const go = (never: boolean) => void run(() => api.dismissMessage(m.id, never));
  return (
    <Ask error={error} text={(m.personal?.length ?? 0) > 1 ? 'Die Mail verschwindet im ERP nur für dich, in Gmail bleibt sie.'
      : 'Die Mail verschwindet aus dem ERP, in Gmail bleibt sie.'}>
      <button type="button" className="erp-linkbtn" disabled={busy} onClick={() => go(false)}
        data-tip="Weitere Mails von diesem Absender kommen wie bisher. Zurückholen unter «Übrige Mails».">Nur diese Mail</button>
      {!m.ours && <button type="button" className="erp-linkbtn" disabled={busy} onClick={() => go(true)}
        data-tip={`Auch Antworten von ${m.sender.email ?? m.sender.name} kommen nicht mehr aus diesem Postfach ins ERP. Zurücknehmen unter «Übrige Mails».`}>Nie mehr von diesem Absender</button>}
      <button type="button" className="erp-linkbtn is-quiet" onClick={onClose}>Behalten</button>
    </Ask>
  );
}

/** **Diese Mail kam nur an mich, das Gespräch lief bisher für alle** – der Hinweis nennt die Adresse des Hauses. */
function HouseBefore() {
  const house = useQuery({ queryKey: qk.senders(), queryFn: ({ signal }) => api.messageChannels({ signal }), meta: { what: 'Absender' } })
    .data?.find((c) => c.mail && !c.personal);
  return <span className="erp-lab">{house ? `Lief bisher über ${house.label}.` : 'Lief bisher für alle sichtbar.'}</span>;
}

/** Was über der Nachricht steht: der Betreff, sonst was sie ist – ein Anruf sagt seine Richtung. */
export function titleOf({ kind, ours, topic }: { kind: string; ours: boolean; topic: string }): string {
  const call = kind === 'phone' ? (ours ? 'Ausgehender Anruf' : 'Eingehender Anruf') : null;
  if (call) return topic ? `${call}: ${topic}` : call;
  return topic || (kind === 'note' ? 'Notiz' : 'Nachricht');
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
    : !m.ours && m.channel.mail && !m.to_house && !m.personal && m.to.length ? `an ${m.to.map(who).join(', ')}`
    : m.cc.length ? `Cc ${m.cc.map(who).join(', ')}` : m.to.length > 1 ? `an ${m.to.length}` : null);
  // ►►► Intern stehen die Empfänger VORNE im Text – «@Lea Beispiel …». Sie kommen aus dem
  // «An», nicht aus dem Text: wer gefragt ist, sieht man, ohne zu zeigen. ◄◄◄
  const mentions = !m.channel.outside ? [...m.to, ...m.cc] : [];
  // Unter der Nachricht steht höchstens EINE Frage – ein zweiter Klick auf denselben Knopf nimmt sie weg.
  const [asking, setAsking] = useState<'lock' | 'retract' | 'open' | 'dismiss' | null>(null);
  const ask = (what: typeof asking) => () => setAsking((v) => (v === what ? null : what));
  const close = () => setAsking(null);
  const [original, setOriginal] = useState(false);
  const [party, setParty] = useState(false);
  const open = !mirror && m.open;
  const change = m.may_open ? { what: 'open' as const, tip: 'Klick: für alle öffnen' }
    : m.may_lock && m.viewers ? { what: 'lock' as const, tip: 'Klick: ändern, wer es sieht' } : null;
  return (
    <Entry icon={icon} tone={open && m.overdue ? 'over' : 'message'} title={titleOf({ kind: m.channel.kind, ours: m.ours, topic: m.topic })}
      sign={<MailSign m={m} change={change ? { tip: change.tip, open: asking === change.what, onClick: ask(change.what) } : undefined} />}
      who={<button type="button" className="erp-who" data-tip={details(m)} data-tip-list="" aria-expanded={party} onClick={() => setParty(!party)}>{joined([author(m), cc])}</button>}
      todo={`message:${m.id}`} faded={m.planned}
      time={m.planned ? when(m.at) : whenTime(m.at)} timeTip={whenTitle(m.at)}
      right={<>
        <MessageActions m={m} onReply={onReply}
          onLock={m.may_lock && !m.viewers && !m.personal ? ask('lock') : undefined}
          onRetract={m.may_retract ? ask('retract') : undefined}
          onOriginal={m.original ? () => setOriginal(true) : undefined}
          onDismiss={m.may_dismiss ? ask('dismiss') : undefined} />
        {open && <OpenMark m={m} />}
      </>}>
      <div className={m.ours && m.channel.outside ? 'erp-ev-box is-ours' : 'erp-ev-box'}>
        {asking === 'open' && <OpenUp m={m} onClose={close} />}
        {asking === 'lock' && <LockEdit m={m} onClose={close} />}
        {party && <Parties m={m} />}
        {m.body ? <Body text={m.body} mentions={mentions} waits={open} />
          : !m.channel.outside && <span style={{ color: 'var(--fg-3)', fontStyle: 'italic' }}>Erledigt ohne Antwort</span>}
        {(m.signature || m.quote) && <Folded signature={m.signature} quote={m.quote} />}
        <Concerns m={m} at={at} />
        <MailFoot m={m} />
        {m.answered_apart && <span className="erp-lab">Persönlich beantwortet von {m.answered_apart}.</span>}
        {m.house_before && <HouseBefore />}
        {((onReply && !m.ours) || (onDone && open) || m.offer) && (
          <div className="erp-ev-acts">
            {onReply && !m.ours && (
              <button type="button" className="erp-linkbtn erp-ev-reply" onClick={() => onReply(m)}><Reply size={15} aria-hidden />Antworten</button>)}
            {m.offer && <OfferButton m={m} />}
            {onDone && open && <button type="button" className="erp-linkbtn" onClick={() => onDone(m)}>Erledigt ohne Antwort</button>}
          </div>
        )}
        {asking === 'dismiss' && <Dismiss m={m} onClose={close} />}
        {asking === 'retract' && <Retract m={m} onClose={close} />}
        {original && <Original id={`message-${m.id}`} load={(pictures) => api.messageOriginal(m.id, pictures)} onClose={() => setOriginal(false)} />}
      </div>
    </Entry>
  );
}

/** ►► **Aus einer Anfrage der Website wird eine Offerte** ◄◄ – öffnet den Entwurf des Auftrags mit dem, was der Kunde wählte. */
function OfferButton({ m }: { m: Message }) {
  const capture = useCapture();
  const { busy, error, run } = useAction('Der Entwurf liess sich nicht öffnen.');
  if (!capture?.startOrder) return null;
  const start = () => run(async () => {
    const d = await api.inquiryDraft(m.id);
    capture.startOrder?.({ inquiry: String(m.id), party: String(d.party), title: d.title,
      ...(d.template ? { template: String(d.template) } : {}) }, d.lines.map((l) => ({ ...l })));
  });
  return (
    <>
      <button type="button" className="erp-linkbtn erp-ev-reply" disabled={busy} onClick={() => void start()}><FileText size={15} aria-hidden />Offerte erstellen</button>
      {error && <ErrorText msg={error} />}
    </>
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
    <div className="erp-ask">
      {m.viewers ? (
        <>
          <LockPeople value={m.viewers} creator={creator}
            onChange={(v) => save(v.map((p) => p.object_id))} />
          <OpenForAll busy={busy} onOpen={() => save(null)} />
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
          <ObjId value={f.document_object_id} still />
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
                  origin: { message: m.id, index: draft.index }, viewers: m.personal ?? m.viewers ?? null,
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

/** ►►► **Die Nachricht, die gleich hinausgeht** – blass zuoberst im Verlauf, so wie sie danach dasteht: Betreff, Zeichen,
 *  von wem an wen; dazu die Sekunden und «Rückgängig». Nach drei Sekunden ist sie eine gewöhnliche Nachricht. ◄◄◄ */
export type Sending = { title: string; body: string; from: string; to: string; sign: Sign | null; left: number; undo: () => void;
  /** Wie es dasteht: eine Mail hellblau, intern grau – wie die Nachricht danach. */
  internal: boolean; verb: string };

export function SendingRow({ s }: { s: Sending }) {
  // Die Eingabe ist zu: der Fokus geht hierher – die nächste Taste Tab trifft «Rückgängig», eine Leertaste löst nichts aus.
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { ref.current?.focus({ preventScroll: true }); }, []);
  return (
    <div ref={ref} tabIndex={-1} role="status" style={{ outline: 'none' }}>
      <Entry icon={Clock} tone="message" sign={s.sign && <SignBadge sign={s.sign} />} title={s.title}
        who={joined([s.from, s.to ? `an ${s.to}` : null])} faded
        time={`${s.left} s`} right={<>{s.verb}
          <button type="button" className="erp-linkbtn" onClick={s.undo}>Rückgängig</button></>}>
        <div className={s.internal ? 'erp-ev-box' : 'erp-ev-box is-ours'}><div className="erp-ev-text">{s.body}</div></div>
      </Entry>
    </div>
  );
}
