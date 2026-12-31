'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ArrowDownUp, Check, ChevronDown, Clock, Eye, Mail, MessagesSquare, Phone, Reply, Send, Sparkles, StickyNote, UserRoundPlus, X } from 'lucide-react';
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { jumpTo } from '@/lib/jump';
import meta from '@/lib/site-meta.json';
import { api } from '@/lib/api';
import { useOutside } from '@/lib/use-outside';
import type { Message, MessageChannel, MessageIn } from '@/types';
import { notify } from '@/lib/notice';
import { DELIVERIES, Delivery, ICON_BTN, KINDS, Kind, Mode, Person, topicColor } from '@/components/erp/communication/shared';
import { Sending, titleOf } from '@/components/erp/communication/timeline';
import { CHIP, HIT, LIST, People } from '@/components/erp/communication/people';
import { LockButton, LockPeople, withCreator } from '@/components/erp/lock';
import { MailSign } from '@/components/erp/communication/sign';
import { ProposalLeft } from '@/components/erp/capture/proposal-left';
import { ASKED, errorText, refusalOf, useAction } from '@/lib/use-action';
import { AnywayButton } from '@/components/erp/controls';
import { MAIL_OFFERED, PAPER_WORDS, paperBody, staysHome, takeMail, type InvoiceDraft, type Ref } from '@/lib/mail-draft';
import { AttachedRows, Concerns } from '@/components/erp/communication/attached';
import { MailPreview } from '@/components/erp/communication/preview';
import { GREETING, REPLY_PREFIX } from '@/lib/vocab';
import { greetingFor, openGap, takeAsk, withoutGreeting } from '@/lib/mail-draft';
import { useNarrow } from '@/lib/use-narrow';
import { ComposeFrame } from '@/components/erp/communication/compose-frame';
import { signOf } from '@/lib/mail-sign';
import { SEP, joined } from '@/lib/words';
import { addDays, today, when, whenTitle } from '@/lib/when';
import { LATER, dayAt, isExact, laterAt, laterDay } from '@/lib/later';
import { DayField } from '@/components/form/field';

// ─── Eingabe ────────────────────────────────────────────────────────────────

function ComposerRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start', padding: '7px 0',
      borderBottom: '1px solid var(--border-1)' }}>
      <span style={{ width: 84, flex: 'none', fontSize: 12, color: 'var(--fg-3)', paddingTop: 4 }}>{label}</span>
      {children}
    </div>
  );
}

/** ►►► **Senden ist ein Symbol – wie in jedem Chat.** ◄◄◄ Was er tut, steht im Hover; was
 *  noch fehlt, ebenso (gesperrt, mit Grund). */
function SendButton({ mode, verb, problem, busy }: {
  mode: Mode; verb: string; problem: string | null; busy: boolean;
}) {
  const Icon = mode === 'internal' ? MessagesSquare : mode === 'phone' ? Check : Send;
  const off = busy || !!problem;
  const tip = problem ?? verb;
  return (
    // Die Blase hängt an der Hülle – an einem gesperrten Knopf feuert kein Zeiger-Ereignis.
    <span data-tip={tip} style={{ display: 'inline-flex' }}>
      <button type="submit" aria-label={tip} disabled={off}
        style={{ width: 40, height: 40, borderRadius: 'var(--r)', border: 0, flex: 'none',
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
          cursor: off ? 'not-allowed' : 'pointer', color: off ? 'var(--fg-4)' : 'var(--fg-on-red)',
          background: off ? 'var(--bg-3)' : 'var(--inexxio-red)' }}>
        <Icon size={17} />
      </button>
    </span>
  );
}

/** Die Leiste: die gewählte Art trägt Symbol und Wort (dunkle Pille), die übrigen nur ihr
 *  Symbol – der Name steht im Hover. So bleibt sie kurz. */
function KindBar({ value, onPick, noMail }: {
  value: string; onPick: (k: Kind) => void;
  /** Warum hier keine Mail geht – die Art ist dann gesperrt, mit diesem Grund. */
  noMail: string | null;
}) {
  return (
    <div role="radiogroup" aria-label="Art" style={{ display: 'inline-flex', alignItems: 'center', gap: 2,
      maxWidth: '100%', flexWrap: 'wrap' }}>
      {KINDS.map((k) => {
        const on = value === k.key;
        const off = k.key === 'email' ? noMail : null;
        return (
          // Der Grund hängt an der Hülle – an einem gesperrten Knopf feuert kein Zeiger-Ereignis.
          <span key={k.key} data-tip={off ?? (on ? k.tip : `${k.label} – ${k.tip}`)} style={{ display: 'inline-flex', alignItems: 'center' }}>
            <button type="button" role="radio" aria-checked={on} aria-label={off ? `${k.label}: ${off}` : k.label} disabled={!!off} onClick={() => onPick(k)}
              style={{ border: 0, height: 30, padding: on ? '0 12px 0 10px' : '0 8px', borderRadius: 'var(--r)',
                font: 'inherit', fontSize: 13, fontWeight: 600, display: 'inline-flex', alignItems: 'center',
                gap: 6, cursor: off ? 'not-allowed' : 'pointer', transition: 'background .12s, color .12s',
                background: on ? 'var(--fg-1)' : 'transparent', color: on ? 'var(--bg-1)' : off ? 'var(--fg-4)' : 'var(--fg-3)' }}>
              <k.Icon size={15} />{on && k.label}
            </button>
          </span>
        );
      })}
    </div>
  );
}

/** ►►► **Die Anrede steht IN der Nachricht, wie sie hinausgeht** – fest, nicht änderbar. ◄◄◄
 *  Der Name ist ein Platzhalter, je Person eingesetzt (``inquiry.hello``, in der Sprache der Mail); im Hover die
 *  echten Anreden. */
function Greeting({ to, hello }: { to: Person[]; hello: string }) {
  const names = to.slice(0, 4).map((p) => `${hello} ${p.name}`).join('\n')
    + (to.length > 4 ? `\n… und ${to.length - 4} weitere` : '');
  return (
    <div style={{ display: 'flex', alignItems: 'baseline', gap: 6, flexWrap: 'wrap', paddingTop: 10,
      fontSize: 14, lineHeight: '20px', cursor: 'default', userSelect: 'none' }}>
      <span>{hello}</span>
      <span data-tip={to.length ? `Wird je Person eingesetzt:\n${names}` : 'Wird je Person eingesetzt'}
        style={{ background: 'var(--bg-3)', color: 'var(--fg-2)', borderRadius: 'var(--r)', padding: '0 6px' }}>
        Vorname Name</span>
    </div>
  );
}

/** «Von»: in wessen Namen die Mail hinausgeht – mein eigenes Postfach oder das einer
 *  eigenen Gesellschaft; angeboten wird nur, was verbunden ist (sagt der Server). **Er sieht
 *  aus wie «An»**: ein Chip, und bei mehr als einem Postfach klappt ein Klick dieselbe
 *  Liste auf – getippt wird nichts, es gibt nur diese. */
function From({ mails, value, onChange, me }: {
  mails: MessageChannel[]; value?: MessageChannel; onChange: (key: string) => void; me: Person;
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useOutside(open, () => setOpen(false), [box]);
  if (!mails.length) {
    return <span style={{ fontSize: 13, color: 'var(--danger)', paddingTop: 4 }}
      data-tip="Ein Postfach verbindet ein Admin am Datensatz der Gesellschaft">
      Kein Postfach verbunden</span>;
  }
  // ►► **Die Adresse steht da** (U86) – sie sagt, ob die Mail vom Haus oder von mir persönlich kommt; im Hover, wer sie sieht. ◄◄
  const text = (c: MessageChannel) => c.label;
  const tip = (c: MessageChannel) => (c.personal ? `${me.name}${SEP}persönlich: nur die Beteiligten sehen die Mail`
    : [c.name, me.name, 'alle im ERP sehen die Mail'].filter(Boolean).join(SEP));
  // Ohne Wahl (die Mail kam in einem Postfach an, das nicht mehr verbunden ist) wählt der
  // Mensch – es wird nie still ein anderes genommen.
  const cur = value;
  if (mails.length === 1 && cur) {
    return <span style={CHIP} data-tip={tip(cur)}><span className="truncate">{text(cur)}</span></span>;
  }
  return (
    <div ref={box} style={{ position: 'relative', flex: 1, minWidth: 0, display: 'flex',
      alignItems: 'center', minHeight: 28 }}>
      <button type="button" onClick={() => setOpen(!open)} aria-haspopup="listbox"
        aria-expanded={open} aria-label="Von" style={{ ...CHIP, border: 0, cursor: 'pointer',
          fontFamily: 'inherit', fontWeight: 400, lineHeight: '26px', padding: '0 6px 0 10px',
          ...(cur ? {} : { color: 'var(--danger)' }) }}>
        {cur ? <span className="truncate" data-tip={tip(cur)}>{text(cur)}</span>
          : <span className="truncate" data-tip="Das Postfach, in dem diese Mail ankam, ist nicht verbunden">
            Postfach wählen</span>}
        <ChevronDown size={13} style={{ flex: 'none', color: 'var(--fg-3)' }} />
      </button>
      {open && (
        <div role="listbox" aria-label="Von" style={LIST}>
          {mails.map((c) => (
            <button key={c.key} type="button" role="option" aria-selected={c.key === cur?.key}
              onClick={() => { onChange(c.key); setOpen(false); }} style={HIT}
              className="bg-transparent hover:bg-bg-2">
              <span className="truncate" style={{ fontWeight: c.key === cur?.key ? 600 : 400 }}>{text(c)}</span>
              <span className="truncate" style={{ marginLeft: 'auto', color: 'var(--fg-3)', fontSize: 12 }}>{c.personal ? 'nur die Beteiligten' : c.name}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

type Set<T> = (v: T) => void;

/** ►►► **Die Zeile «Versand»** – nur, wenn zwei oder mehr im «An» stehen: alle sehen einander
 *  (eine Mail), oder jede Person bekommt ihre eigene, mit Anrede (Rundschreiben); als
 *  Newsletter nur an Angemeldete, mit Abmeldelink. Keine eigene Maske – dieselbe Eingabe. ◄◄◄ */
function Spread({ delivery, setDelivery }: { delivery: Delivery; setDelivery: Set<Delivery> }) {
  const single = delivery !== 'mail';
  const seg = (on: boolean) => ({ border: 0, height: 26, padding: '0 12px', borderRadius: 'var(--r)',
    fontSize: 12, cursor: 'pointer', fontFamily: 'inherit', fontWeight: on ? 600 : 400,
    background: on ? 'var(--bg-1)' : 'transparent', color: on ? 'var(--fg-1)' : 'var(--fg-3)',
    boxShadow: on ? 'var(--shadow-sm)' : 'none' }) as const;
  return (
    <ComposerRow label="Versand">
      <span style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 8, minHeight: 28 }}>
        <span role="radiogroup" aria-label="Versand" style={{ display: 'inline-flex', padding: 2, gap: 2,
          borderRadius: 'var(--r)', background: 'var(--bg-3)' }}>
          <button type="button" role="radio" aria-checked={!single} onClick={() => setDelivery('mail')}
            data-tip="Eine Mail – im «An» und «Cc» sehen alle einander" style={seg(!single)}>Alle sehen einander</button>
          <button type="button" role="radio" aria-checked={single}
            onClick={() => setDelivery(single ? delivery : 'circular')}
            data-tip="Rundschreiben – jede Person ihre eigene Mail, mit Anrede" style={seg(single)}>Jede Person einzeln</button>
        </span>
        {single && (
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12,
            color: 'var(--fg-2)', cursor: 'pointer' }}
            data-tip="Werbung – geht nur an Angemeldete und trägt den Abmeldelink">
            <input type="checkbox" checked={delivery === 'newsletter'}
              onChange={(e) => setDelivery(e.target.checked ? 'newsletter' : 'circular')} style={{ margin: 0 }} />
            Als Newsletter
          </label>
        )}
      </span>
    </ComposerRow>
  );
}

/** Senden bzw. erinnern: eine der festen Zeiten oder jeder andere Tag ab morgen, um 09:00. */
function LaterRow({ mode, later, setLater, setDayOff }: {
  mode: Mode; later: string; setLater: Set<string | null>;
  /** Im Feld steht gerade kein Tag ab morgen – dann wird nicht gesendet (sonst ginge es still zur vorigen Zeit). */
  setDayOff: Set<boolean>;
}) {
  const first = addDays(today(), 1);
  const chosen = laterDay(later);
  /** Eine feste Zeit leert das Feld – auch, was darin noch kein Tag war. */
  const [round, setRound] = useState(0);
  return (
    <ComposerRow label={mode === 'phone' ? 'Zeitpunkt' : mode === 'internal' ? 'Erinnern' : 'Senden'}>
      <span style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center', minWidth: 0 }}>
        {isExact(later) && later !== dayAt(chosen) && (
          <span className="tabular-nums" data-tip={when(later)} style={{ height: 26, padding: '0 10px', borderRadius: 'var(--r)', fontSize: 13,
            display: 'inline-flex', alignItems: 'center', background: 'var(--fg-1)', color: 'var(--bg-1)' }}>
            {whenTitle(later)}</span>
        )}
        {LATER.map((l) => (
          <button key={l.key} type="button" onClick={() => { setRound(round + 1); setLater(l.key); }}
            style={{ border: 0, height: 26, padding: '0 10px', borderRadius: 'var(--r)', fontSize: 13,
              cursor: 'pointer', background: later === l.key ? 'var(--fg-1)' : 'var(--bg-3)',
              color: later === l.key ? 'var(--bg-1)' : 'var(--fg-1)' }}>{l.label}</button>
        ))}
        <span style={{ flex: '0 1 230px', minWidth: 0, marginTop: 6 }}>
          <DayField key={round} name="later_day" label="Anderer Tag, 09:00" value={chosen >= first ? chosen : ''} min={first}
            onChange={(iso) => setLater(iso ? dayAt(iso) : 'tomorrow')} onInvalid={setDayOff} />
        </span>
      </span>
    </ComposerRow>
  );
}

function Fields(p: {
  mode: Mode; me: Person; person: Person; channel?: MessageChannel; mails: MessageChannel[];
  setChannel: Set<string>;
  to: Person[]; setTo: Set<Person[]>; cc: Person[]; setCc: Set<Person[]>;
  bcc: Person[]; setBcc: Set<Person[]>; showCc: boolean; setShowCc: Set<boolean>;
  showBcc: boolean; setShowBcc: Set<boolean>;
  subject: string; setSubject: Set<string>;
  /** Die Anliegen dieser Person – zur Auswahl im Betreff (oder ein neues tippen). */
  topics: string[];
  /** Bei einer Antwort steht der Betreff fest – wie in Gmail. */
  fixed: boolean; locked: ReadonlySet<number>;
  later: string | null; setLater: Set<string | null>; setDayOff: Set<boolean>;
  incoming: boolean; setIncoming: Set<boolean>;
  delivery: Delivery;
  /** Stehen zwei oder mehr im «An» einer neuen Mail, fragt die Zeile «Versand», wie sie
   *  hinausgeht – sonst gibt es sie nicht. */
  spread: boolean; setDelivery: Set<Delivery>;
}) {
  const { mode, me, person, channel, mails, setChannel, to, setTo, cc, setCc, bcc, setBcc,
    showCc, setShowCc, showBcc, setShowBcc, subject, setSubject, topics, fixed, locked, later,
    setLater, setDayOff, incoming, setIncoming, delivery, spread, setDelivery } = p;
  // Rundschreiben und Newsletter gehen an jede Person einzeln – ohne Cc und Bcc.
  const single = mode === 'email' && delivery !== 'mail';
  /** Intern: das Feld «Frage an» steht da. An einer Antwort («ändern») gleich. */
  const [asking, setAsking] = useState(fixed);
  const chip = (x: Person) => <span style={{ flex: 1, minWidth: 0 }}>
    <span style={CHIP}><span className="truncate">{x.name}</span></span></span>;
  // Wer beantwortet wird, lässt sich nicht entfernen – nur zwischen «An» und «Cc» schieben.
  const toCc = (x: Person) => { setTo(to.filter((v) => v !== x)); setCc([...cc, x]); setShowCc(true); };
  const toTo = (x: Person) => { setCc(cc.filter((v) => v !== x)); setTo([...to, x]); };
  const contact = (
    <People value={to} onChange={setTo} locked={locked}
      onMove={mode === 'email' ? toCc : undefined} moveTip="Ins «Cc» schieben"
      staff={mode === 'internal'} autoFocus={asking && !to.length} onLeave={() => setAsking(false)}
      placeholder="Name eintippen" />
  );
  // ►► **Intern beginnt als Notiz** (U97): wer jemanden fragen will, holt das Feld dazu – leer verlassen klappt es zu. ◄◄
  const askSomeone = mode === 'internal' && !asking && !to.length && (
    <button type="button" className="erp-linkbtn" onClick={() => setAsking(true)}
      data-tip="Die Person bekommt eine Aufgabe, keine Mail."><UserRoundPlus size={14} aria-hidden /> Jemanden fragen</button>
  );
  // ►►► Ein Anruf hat immer genau zwei: mich und die Person dieses Datensatzes. ◄◄◄ Wählbar
  // ist nur die Richtung – wer hat wen angerufen?
  const swap = (
    <button type="button" onClick={() => setIncoming(!incoming)} aria-label="Richtung tauschen"
      data-tip="Richtung tauschen" style={{ border: 0, background: 'none', fontSize: 12,
        color: 'var(--fg-3)', cursor: 'pointer', paddingTop: 4, flex: 'none', display: 'inline-flex',
        alignItems: 'center', gap: 4, fontFamily: 'inherit' }}>
      <ArrowDownUp size={13} />{incoming ? 'Wurde angerufen' : 'Ich habe angerufen'}
    </button>
  );
  const link = { border: 0, background: 'none', fontSize: 12, color: 'var(--fg-3)',
    cursor: 'pointer', paddingTop: 4, flex: 'none', fontFamily: 'inherit' } as const;
  return (
      <div style={{ marginTop: 6 }}>
        {mode === 'email' && (
          <ComposerRow label="Von"><From mails={mails} value={channel} onChange={setChannel} me={me} /></ComposerRow>
        )}
        {mode === 'phone' && <ComposerRow label="Von">{chip(incoming ? person : me)}{swap}</ComposerRow>}
        {askSomeone ? fixed && <div style={{ padding: '7px 0' }}>{askSomeone}</div> : <ComposerRow label={mode === 'internal' ? 'Frage an' : single ? 'Einzeln an' : 'An'}>
          {mode === 'phone' ? chip(incoming ? me : person) : contact}
          {/* Cc und Bcc wie in Gmail: ein Klick klappt das Feld auf, leer verlassen klappt es zu. */}
          {mode === 'email' && !single && (!showCc || !showBcc) && (
            <span style={{ display: 'inline-flex', gap: 20, flex: 'none' }}>
              {/* Kein Fokuswechsel beim Drücken: sonst klappte ein leeres Feld schon zu, und der
                  Klick träfe den Knopf, der dabei an seine Stelle rückt. */}
              {!showCc && <button type="button" className="erp-reach" onMouseDown={(e) => e.preventDefault()}
                onClick={() => setShowCc(true)} style={link}>Cc</button>}
              {!showBcc && <button type="button" className="erp-reach" onMouseDown={(e) => e.preventDefault()}
                onClick={() => setShowBcc(true)} style={link}>Bcc</button>}
            </span>
          )}
        </ComposerRow>}
        {mode === 'email' && !single && showCc && (
          <ComposerRow label="Cc"><People value={cc} onChange={setCc} locked={locked} onMove={toTo}
            moveTip="Ins «An» schieben" autoFocus={!cc.length} onLeave={() => setShowCc(false)} /></ComposerRow>
        )}
        {mode === 'email' && !single && showBcc && (
          <ComposerRow label="Bcc"><People value={bcc} onChange={setBcc} autoFocus={!bcc.length}
            onLeave={() => setShowBcc(false)} /></ComposerRow>
        )}
        {spread && <Spread delivery={delivery} setDelivery={setDelivery} />}
        {!fixed && (
          <ComposerRow label="Betreff">
            {/* Ein bestehendes Anliegen wählen oder ein neues tippen – Pflicht, ausser bei einer Notiz. */}
            <input value={subject} onChange={(e) => setSubject(e.target.value)} list="msg-topics"
              aria-label="Betreff" placeholder={mode === 'internal' && !to.length && !later ? 'Freiwillig bei einer Notiz' : 'Worum geht es?'}
              style={{ border: 0, outline: 'none', font: 'inherit', fontSize: 13, flex: 1,
                minWidth: 0, background: 'transparent', minHeight: 28 }} />
            <datalist id="msg-topics">{topics.map((t) => <option key={t} value={t} />)}</datalist>
            {askSomeone}
          </ComposerRow>
        )}
        {later !== null && <LaterRow mode={mode} later={later} setLater={setLater} setDayOff={setDayOff} />}
      </div>
  );
}

/** Intern ohne Empfänger, aber mit Zeit: der Server setzt, wer schreibt, ins «An» (`communication.create`). */
const SELF = 'Erinnerung an Sie selbst';

const MODE_OF: Record<string, Mode> = { email: 'email', phone: 'phone', internal: 'internal', note: 'internal' };

/** Worauf ein Klick auf «Antworten» zielt – mit einem Zähler, damit derselbe Klick auf
 *  dieselbe Nachricht ein zweites Mal wirkt. */
export type Target = { m: Message; n: number; quiet?: boolean };

/** Wie lange «Rückgängig» steht, bevor eine Mail wirklich hinausgeht. */
const UNDO_MS = 3000;

/** Was die Eingabe trägt – genug, um sie nach «Rückgängig» genau so wiederherzustellen. */
type Draft = {
  mode: Mode; incoming: boolean;
  to: Person[]; cc: Person[]; bcc: Person[]; showCc: boolean; showBcc: boolean; subject: string;
  reply: Message | null; mailKey?: string; body: string; later: string | null;
  delivery: Delivery;
  /** Das Schloss: wer sie sehen darf – `null` = offen. */
  viewers: Person[] | null;
  /** Aus einem Vorschlag (`lib/open-message`) – mit dem Senden bzw. Speichern erledigt. */
  handgriff?: number;
  /** Was der Vorschlag sonst noch sagte und hier keinen Platz hat – oben genannt. */
  lost: string[];
  /** «Betrifft» und die Dokumente, die die Mail hinausträgt (Senden U20). */
  about: Ref[]; documents: Ref[];
  /** ✕ an «Betrifft: <Person>» – die Nachricht gehört dann nicht an den Datensatz, an dem sie
   *  geschrieben wird (er steht nur da, wenn die Person nicht selbst Empfänger ist). */
  homeOff: boolean;
  /** Der Gruss am Schluss, wie der Mensch ihn änderte – `null` = der des Postfachs (Entscheid 12). */
  closing: string | null;
  /** «Rechnung stellen» am Auftrag: die Mail stellt sie – «Freigeben und senden» (`MessageIn.invoice`). */
  invoice: InvoiceDraft | null;
};

/** Wie wir dieser Person schreiben: ohne E-Mail (`null`) beginnt die Eingabe mit dem Anruf. */
const firstMode = (person: Person): Mode => (person.email === null ? 'phone' : 'email');

/** Eine leere Eingabe – an diese Person, ausser intern (dort an niemanden: eine Notiz). */
function blank(person: Person, mode: Mode = firstMode(person)): Draft {
  return {
    mode, incoming: false, to: mode === 'internal' ? [] : [person], cc: [], bcc: [],
    showCc: false, showBcc: false, subject: '', reply: null, mailKey: undefined, body: '',
    later: null, delivery: 'mail', viewers: null, handgriff: undefined, lost: [],
    about: [], documents: [], homeOff: false, closing: null, invoice: null,
  };
}

/** Der Betreff ohne «Re:», «AW:» … – wie das Anliegen dasteht (``domain.title``, dasselbe
 *  Muster aus `lib/vocab`). */
const REPLY = new RegExp(REPLY_PREFIX, 'i');
export const bare = (subject: string) => subject.replace(REPLY, '').replace(/\s+/g, ' ').trim();

/** **Was an einem Datensatz getippt, aber noch nicht gespeichert ist** (ohne Person), solange das ERP offen ist: wer kurz
 *  woanders nachsieht, findet seinen Text wieder. Nie der Entwurf eines Vorschlags – der bleibt an seiner Karte. */
const typed = new Map<number, string>();

export function Composer({ person, record = false, me, channels, target = null, topics = [], onSent, onSending }: {
  /** An wem oder woran geschrieben wird. */
  person: Person;
  /** Kein Mensch, ein Datensatz (Artikel, Auftrag, Firma …): dieselbe Eingabe, nur intern – Notiz, Frage, Erinnerung (U125). */
  record?: boolean;
  me: Person; channels: MessageChannel[]; target?: Target | null;
  topics?: string[]; onSent: () => void;
  /** Die Mail, die gerade drei Sekunden wartet – sie steht im Verlauf, nicht hier. */
  onSending: (s: Sending | null) => void;
}) {
  const mails = channels.filter((c) => c.mail);
  // ►►► **EIN Zustand für die Eingabe** (`Draft`) – derselbe, den «Rückgängig»
  // wiederherstellt. `reply`: worauf geantwortet wird (nur Betreff und Empfänger, kein
  // «Antwort auf»); `incoming`: beim Anruf «wurde angerufen» – dann ist der Kontakt der
  // Absender (der Server tauscht); `delivery`: Mail · Rundschreiben · Newsletter, nur bei
  // einer neuen E-Mail. ◄◄◄
  const [draft, setDraft] = useState<Draft>(() => (record
    ? { ...blank(person, 'internal'), body: typed.get(person.object_id) ?? '' } : blank(person)));
  useEffect(() => {
    if (!record) return;
    if (draft.body.trim() && !draft.handgriff) typed.set(person.object_id, draft.body); else typed.delete(person.object_id);
  }, [record, person.object_id, draft.body, draft.handgriff]);
  /** Die wievielte Nachricht in dieser Eingabe – gesendet, geleert oder ein neuer Entwurf zählt weiter. */
  const round = useRef(0);
  const patch = (p: Partial<Draft>) => setDraft((d) => ({ ...d, ...p }));
  const { mode, incoming, to, cc, bcc, showCc, showBcc, subject, reply, mailKey, body, later,
    delivery, viewers, about, documents, homeOff, closing, invoice } = draft;
  /** Die Mail, wie sie hinausginge (`POST /erp/messages/preview`) – gezeigt im Blatt; mit einer
   *  Rechnung (Offerte, Anzahlung, Teil) darunter ihr Papier ohne Nummer. */
  const [preview, setPreview] = useState<{ html: string; papers: string[] } | null>(null);
  const setTo: Set<Person[]> = (v) => patch({ to: v });
  const setCc: Set<Person[]> = (v) => patch({ cc: v });
  const setBcc: Set<Person[]> = (v) => patch({ bcc: v });
  const setShowCc: Set<boolean> = (v) => patch({ showCc: v });
  const setShowBcc: Set<boolean> = (v) => patch({ showBcc: v });
  const setSubject: Set<string> = (v) => patch({ subject: v });
  const setMailKey: Set<string> = (v) => patch({ mailKey: v });
  const setLater: Set<string | null> = (v) => patch({ later: v });
  const setIncoming: Set<boolean> = (v) => patch({ incoming: v });
  // Bei einer Antwort stehen die Empfänger als eine Zeile da; «ändern» klappt sie auf.
  const [edit, setEdit] = useState(false);
  const [dayOff, setDayOff] = useState(false);
  const { busy, error, setError, run } = useAction('Konnte nicht gespeichert werden.');
  // ►►► Zugeklappt EINE Zeile wie bei WhatsApp – der Rest erscheint beim Hineinklicken. ◄◄◄
  // Offen bleibt sie, solange darin etwas steht oder eine Nachricht ihre drei Sekunden wartet.
  const [open, setOpen] = useState(false);
  const textRef = useRef<HTMLTextAreaElement>(null);
  // Die Mail, die gleich hinausgeht – mit allem, was «Rückgängig» wiederherstellt.
  const [held, setHeld] = useState<{ draft: Draft; row: Omit<Sending, 'left' | 'undo'> } | null>(null);
  const pending = useRef<{ timer: ReturnType<typeof setTimeout>; payload: MessageIn; handgriff?: number } | null>(null);
  const sent = useRef(onSent);
  sent.current = onSent;

  const calledIn = mode === 'phone' && incoming;
  // Pflicht bleibt nur der Absender dessen, worauf ich antworte – ausser ich bin es selbst und
  // schrieb von uns aus (kam es von aussen, auch von meiner privaten Adresse, gilt die Antwort mir).
  const asker = reply && (reply.sender.object_id !== me.object_id || !reply.ours)
    ? reply.sender.object_id : null;
  // Intern geht nichts an ihn – dort ist die Antwort an ihn gar nicht gemeint.
  // Ein Anruf geht ohnehin an genau diese Person – dort wird nichts gewählt.
  const free = mode === 'phone' || mode === 'internal';
  const locked = new Set(asker !== null && !free ? [asker] : []);
  const reached = asker === null || free || [...to, ...cc].some((p) => p.object_id === asker);
  // Woraus eine Antwort hinausgeht, sagt der Server: war das Haus beteiligt, aus seinem Postfach, sonst aus meinem.
  const cameIn = reply && mails.find((c) => c.key === (reply.reply_channel ?? reply.channel.key))?.key;
  // Die Mail kam in einem Postfach an, das nicht mehr verbunden ist: gewählt wird von Hand.
  // Ebenso, wenn ein Vorschlag ein Postfach nennt, das es hier nicht gibt – nie still ein anderes.
  const lost = mode === 'email' && (mailKey ? mails.length > 0 && !mails.some((c) => c.key === mailKey)
    : !!reply?.channel.mail && !cameIn);
  // Intern an niemanden ist eine Notiz – das entscheidet der Server (`communication.write`).
  const channel = mode === 'email'
    ? (lost ? undefined : mails.find((c) => c.key === (mailKey ?? cameIn)) ?? mails[0])
    : channels.find((c) => c.kind === mode && !c.mail);
  // ►► Anrede und Gruss stehen in der Sprache da, in der die Mail hinausgeht (`sending.mail_language`: wie ihr Papier, sonst wie die Empfängerin). ◄◄
  const lettered = mode === 'email' && !!channel?.mail;
  const reach = to.map((p) => p.object_id);
  const carried = documents.map((d) => d.object_id);
  const { data: ends } = useQuery({ queryKey: ['mail-letter', channel?.key, reach, carried, invoice?.order.object_id], enabled: lettered,
    queryFn: () => api.mailLetter(channel?.key ?? '', reach, carried, invoice?.order.object_id), placeholderData: keepPreviousData });
  const hello = ends?.hello ?? GREETING;
  // Steht nur die Anrede da, die von selbst kam, folgt sie der Sprache und der Person – was jemand schrieb, bleibt.
  const greeted = useRef({ hello: GREETING, name: '' });
  const only = to.length === 1 ? to[0].name : '';
  useEffect(() => {
    const was = greeted.current;
    greeted.current = { hello, name: only };
    setDraft((d) => (only && d.body && [was.name, only].some((n) => n && !withoutGreeting(d.body, n, was.hello).trim())
      ? { ...d, body: greetingFor(only, hello) } : d));
  }, [hello, only]);
  // Eine Antwort trägt den Betreff ihres Anliegens fest – so erledigt sie es. Hat die Mail
  // keinen, wird er getippt. Eine Mail, die ein Papier stellt, heisst wie das Papier («Rechnung
  // 100000207») – den Betreff setzt der Server mit der Nummer (Inhaber 20.12.2026).
  const fixed = !!reply?.reply_subject || !!invoice;
  const theSubject = reply?.reply_subject || subject;

  // ►►► «Antworten»: fester Betreff, alle Beteiligten – wie «Allen antworten». ◄◄◄ Wer im
  // «Cc» stand, bleibt im «Cc»; ich selbst falle heraus – ausser die Mail kam von mir von
  // aussen (meine private Adresse): dann geht die Antwort an mich.
  // ►►► **Ein fertiger Entwurf** (`lib/mail-draft`) – «Senden» an einem Dokument, ein Papier vom Auftrag oder die
  // Nachricht eines Vorschlags (Mail, Anruf, Intern, Notiz): alles steht hier zum Ändern, geschrieben wird erst mit
  // dem gewöhnlichen Knopf, und erst dann ist der Vorschlag erledigt. ◄◄◄
  /** Wie der letzte Entwurf hier ankam – weicht der Text davon ab, hat ihn ein Mensch geändert. */
  const arrived = useRef({ subject: '', body: '' });
  useEffect(() => {
    const take = () => {
      const m = takeMail(person.object_id);
      // «Schreiben» aus der Liste: die Eingabe geht auf, wie sie ist.
      if (!m && takeAsk(person.object_id)) { setOpen(true); setTimeout(() => jumpTo(textRef.current, 'nearest'), 0); }
      if (!m) return;
      const show = () => { setOpen(true); setTimeout(() => jumpTo(textRef.current, 'nearest'), 0); };
      if (m.handgriff && pending.current?.handgriff === m.handgriff) { flushRef.current(); return; }   // er wird eben gespeichert
      const d = now.current;
      if (m.handgriff && d.handgriff === m.handgriff) { show(); return; }       // er ist schon offen: Getipptes bleibt
      // **Getipptes überschreibt kein zweiter Entwurf**: zuerst das Angefangene, dann der nächste.
      const own = d.to.length === 1 ? withoutGreeting(d.body, d.to[0].name, greeted.current.hello) : d.body;
      if (own.trim() && (d.body !== arrived.current.body || d.subject !== arrived.current.subject)) {
        show();
        setError('Hier steht noch ein angefangener Text. Zuerst speichern oder leeren, dann das Nächste öffnen.');
        return;
      }
      arrived.current = { subject: m.subject, body: m.body };
      flushRef.current();           // was noch wartet, geht jetzt – «Rückgängig» überschriebe sonst diesen Entwurf
      setEdit(false); setError(null); setOpen(true);
      round.current += 1;
      const cc = m.cc ?? [];
      const bcc = m.bcc ?? [];
      setDraft({ ...blank(person, m.mode ?? 'email'), mailKey: m.channel, to: m.to, cc, bcc,
        showCc: cc.length > 0, showBcc: bcc.length > 0, subject: m.subject, body: m.body, about: m.about,
        documents: m.documents, invoice: m.invoice ?? null, viewers: withCreator(m.viewers ?? null, me),
        later: m.at ?? null, incoming: m.incoming ?? false, delivery: m.delivery ?? 'mail',
        closing: m.closing ?? null, handgriff: m.handgriff, lost: m.lost ?? [], homeOff: !staysHome(m) });
      // Stand die Eingabe schon offen, holt sie der Fokus nicht ins Bild.
      setTimeout(() => jumpTo(textRef.current, 'nearest'), 0);
    };
    take();
    window.addEventListener(MAIL_OFFERED, take);
    return () => window.removeEventListener(MAIL_OFFERED, take);
  }, [person.object_id]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!target) return;
    // Die stille Vorbelegung beim Öffnen weicht einem Entwurf, der eben hierher gelegt wurde.
    if (target.quiet && open) return;
    flushRef.current();
    const m = target.m;
    const asked = MODE_OF[m.channel.kind] ?? 'email';
    const next = asked === 'email' ? firstMode(person) : asked;
    const all = m.reply_all.filter((p) => p.object_id !== me.object_id
      || (!m.ours && p.object_id === m.sender.object_id));
    // Ohne Postfach wird es eine interne Nachricht – an sie geht nur, wer zu uns gehört; der
    // Kunde steht dann im «Betrifft».
    const inside = next === 'email' && !mails.length;
    const answer: Mode = inside ? 'internal' : next;
    const inCc = new Set(m.cc.map((p) => p.object_id));
    setEdit(false); setError(null);
    if (!target.quiet) setOpen(true);
    patch({
      // Eine Antwort ist eine andere Nachricht – der Vorschlag im Entwurf bleibt offen.
      handgriff: undefined, lost: [],
      reply: m, mailKey: undefined, incoming: false, delivery: 'mail',
      // Eine Antwort im Faden einer vertraulichen Nachricht bleibt vertraulich (der Dienst
      // erbt das Schloss ohnehin – hier sieht man es vorher).
      viewers: m.viewers ? m.viewers.map((v) => ({ object_id: v.object_id, name: v.name })) : null,
      mode: answer,
      // Wie beim Wechsel der Art: eine geplante Mail wird kein Anruf in der Zukunft.
      later: answer === mode ? later : null,
      to: inside ? [] : all.filter((p) => !inCc.has(p.object_id)),
      cc: inside ? [] : all.filter((p) => inCc.has(p.object_id)),
      showCc: !inside && all.some((p) => inCc.has(p.object_id)), showBcc: false,
    });
    if (target.quiet) return;     // vorbelegt beim Öffnen – kein Sprung, kein Fokus
    textRef.current?.focus();
    jumpTo(textRef.current, 'nearest');
  }, [target]); // eslint-disable-line react-hooks/exhaustive-deps

  /** Eine neue Nachricht statt einer Antwort – freier Betreff, Empfänger von vorn. */
  const fresh = () => {
    setEdit(false);
    setDraft((d) => ({ ...d, reply: null, subject: '', cc: [], bcc: [], showCc: false,
      showBcc: false, to: d.mode === 'internal' ? [] : [person] }));
  };
  const pick = (k: Kind) => {
    setError(null);
    setDraft((d) => ({
      ...d, mode: k.key, incoming: false, delivery: 'mail',
      // Sonst würde aus der geplanten Mail ein Anruf in der Zukunft.
      later: k.key === d.mode ? d.later : null,
      // Die vorbelegte Anrede gehört zur Mail – in einer Notiz oder einem Anruf stünde sie sonst mit.
      body: k.key !== 'email' && d.to.length === 1 ? withoutGreeting(d.body, d.to[0].name, hello) : d.body,
      to: !d.reply ? (k.key === 'internal' ? [] : [person]) : k.key === 'internal' ? [] : d.to,
    }));
  };
  // ►►► Wie eine Mail an mehrere hinausgeht, fragt erst, wer mehrere im «An» hat – eine
  // Antwort und alles ausser E-Mail ist eine Mail. Fällt das «An» auf eine Person zurück,
  // ist es wieder eine gewöhnliche Mail (abgeleitet, nichts zurückzusetzen). ◄◄◄
  const spread = mode === 'email' && !reply && to.length > 1;
  const kind: Delivery = spread ? delivery : 'mail';
  const carries = mode === 'email' && kind === 'mail';
  // ►►► **Wo sie hingehört – sichtbar, nie still** (Inhaber 13.12.2026): ist die Person, an der
  // geschrieben wird, nicht selbst Empfänger, steht sie unter «Betrifft» (intern über einen Kunden,
  // Mail an den Lieferanten wegen eines Kunden). Passt es nicht, nimmt ✕ sie weg – nur wenn jemand
  // anderes die Nachricht bekommt (eine Notiz an niemanden gehört immer hierher). ◄◄◄
  const others = mode === 'phone' ? [] : [...to, ...(kind === 'mail' && mode === 'email' ? [...cc, ...bcc] : [])];
  const away = mode !== 'phone' && kind === 'mail' && !others.some((p) => p.object_id === person.object_id);
  // Gehörte sie danach niemandem, bleibt sie an diesem Datensatz.
  const orphan = !about.length && !others.some((p) => p.object_id !== me.object_id);
  const home = away && (!homeOff || orphan);
  const homeChip = home ? { ref: { object_id: person.object_id, name: person.name },
    onDrop: !record && others.some((p) => p.object_id !== me.object_id) ? () => patch({ homeOff: true }) : null } : null;
  /** Intern an niemanden: Wissen, keine Bitte – sie braucht keinen Betreff (`domain.is_note`). Mit einer Zeit ist es
   *  eine Erinnerung an mich. */
  const isNote = mode === 'internal' && !to.length && !later;
  const verb = mode === 'phone' ? 'Anruf festhalten'
    : mode === 'internal' ? (isNote ? 'Notiz speichern' : !later ? 'Frage stellen' : to.length ? 'Später fragen' : 'Erinnerung setzen')
      : later ? 'Später senden'
        : kind === 'mail' ? (invoice ? 'Freigeben und senden' : 'Senden') : `${DELIVERIES.find((d) => d.key === kind)?.label} senden`;

  // Persönlich: aus dem eigenen Postfach, oder ein Anruf bzw. eine Notiz zu einer persönlichen Mail – der Kreis steht
  // schon fest (`communication._personal_of`), ein Schloss braucht es nicht.
  const apart = !!channel?.personal || (!!reply?.personal && mode !== 'email');
  /** Warum noch nicht gesendet werden kann – dieselben Regeln wie im Dienst, hier nur
   *  früher gesagt: am Knopf, im Hover. ``null`` = vollständig. */
  const problem = !channel ? (mode === 'email'
    ? (lost ? 'Postfach wählen – das dieser Mail ist nicht verbunden' : 'Kein Postfach verbunden')
    : 'Kein Kanal verfügbar')
    : channel.personal && (kind !== 'mail' || (carries && invoice)) ? 'Rundschreiben und Papiere gehen immer von der Adresse der Gesellschaft hinaus – im «Von» wählen'
    : mode === 'email' && !to.length ? 'Mindestens ein Empfänger im «An»'
      : !theSubject.trim() && !isNote ? 'Betreff fehlt'
          : !reached ? `${reply?.sender.name} muss im «An» oder «Cc» stehen`
            : !body.trim() ? 'Text fehlt'
              : dayOff ? 'Einen Tag ab morgen wählen'
              : mode === 'email' && openGap(body) != null ? `Noch offen im Text: [prüfen: ${openGap(body)}]` : null;

  /** ►► **«Entwurf»: die KI schreibt den Text**, der Mensch ändert und sendet. ◄◄ Was bis dahin im Feld stand, holt
   *  «Vorheriger Text» zurück. Beides gilt nur für genau diese Nachricht (`letter`): ist sie inzwischen gesendet, an
   *  jemand anderen oder eine andere Antwort, verfällt es – ein Text über Kunde A steht nie in der Mail an B. */
  const letter = (d: Draft) => [round.current, d.mode, d.reply?.id, d.to.map((p) => p.object_id), d.invoice?.paper].join('|');
  const [prior, setPrior] = useState<{ letter: string; body: string } | null>(null);
  const before = prior?.letter === letter(draft) ? prior.body : null;
  const now = useRef(draft);
  now.current = draft;
  const writer = useAction('Kein Entwurf.');
  const write = () => writer.run(async () => {
    const asked = letter(draft);
    const { text } = await api.writeMail({ person: (to[0] ?? person).object_id, subject: theSubject, text: body.slice(0, 20_000),
      reply: reply ? [reply.body, reply.quote].filter(Boolean).join('\n\n').slice(0, 20_000) : '', about: about.map((r) => r.object_id) });
    if (letter(now.current) !== asked) return;
    setPrior({ letter: asked, body: now.current.body });
    patch({ body: text });
  });

  const restore = (d: Draft) => { setOpen(true); setDraft(d); };
  /** «Vorschau»: die Mail selbst, vom Server gebaut. Der Knopf ist nie
   *  still gesperrt: fehlt noch etwas, sagt ein Klick, was (Befund 13.12.2026: «macht nichts»). */
  const look = async () => {
    if (!channel) return;
    const shown = await run(async () => {
      const mail = await api.previewMessage(payloadOf(channel.key));
      const papers = carries && invoice ? await paperPreview(invoice) : [];
      return { html: mail.html, papers };
    });
    if (shown) setPreview(shown);
  };
  // Leer – die Art bleibt, wie sie gewählt war.
  const clear = () => { round.current += 1; setPrior(null); setOpen(false); setEdit(false); setDraft(blank(person, mode)); };

  /** Der Server fragt, ob das Papier schon gestellt ist (409 `ask`) – «Trotzdem senden» antwortet. */
  const [asked, setAsked] = useState(false);
  const post = async (payload: MessageIn, draft?: Draft, handgriff?: number) => {
    const ok = await run(async () => {
      await api.createMessage(payload, handgriff);
      sent.current();
      return true;
    }, (e) => {
      if (!draft) return;
      // Inzwischen steht schon etwas Neues in der Eingabe: das bleibt, der gescheiterte Text steht in der Meldung.
      if (now.current.body.trim()) {
        notify(`Nachricht «${payload.subject ?? ''}» wurde NICHT gespeichert (${errorText(e, 'Unbekannter Fehler')}). `
          + `Text: ${payload.body}`, Date.now(), { sticky: true });
      } else { restore(draft); setAsked(refusalOf(e, '')?.field === ASKED); }
    });
    return ok ?? false;
  };

  /** Die zurückgehaltene Mail sofort hinausschicken – nach Ablauf, vor einer zweiten oder
   *  beim Verlassen der Ansicht. Eine Mail geht nie verloren, weil jemand weiterklickt. */
  const flush = () => {
    const p = pending.current;
    if (!p) return;
    clearTimeout(p.timer);
    pending.current = null;
    const draft = held?.draft;
    setHeld(null);
    void post(p.payload, draft, p.handgriff);
  };
  const flushRef = useRef(flush);
  flushRef.current = flush;
  useEffect(() => () => {
    const p = pending.current;
    if (!p) return;
    clearTimeout(p.timer);
    // Die Ansicht ist weg – scheitert es, bleibt die Meldung stehen, samt Text.
    void api.createMessage(p.payload, p.handgriff).then(() => sent.current()).catch((e: unknown) => {
      const why = errorText(e, 'Unbekannter Fehler');
      notify(`Nachricht «${p.payload.subject ?? ''}» wurde NICHT gespeichert (${why}). `
        + `Text: ${p.payload.body}`, Date.now(), { sticky: true });
    });
  }, []);
  // Wer das Fenster schliesst, während «Rückgängig» steht, wird gewarnt; geht er trotzdem,
  // geht die Mail noch hinaus.
  useEffect(() => {
    if (!held) return;
    const warn = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ''; };
    const leave = () => flushRef.current();
    window.addEventListener('beforeunload', warn);
    window.addEventListener('pagehide', leave);
    return () => {
      window.removeEventListener('beforeunload', warn);
      window.removeEventListener('pagehide', leave);
    };
  }, [held]);

  /** Was hinausginge – dieselbe Nutzlast für «Senden» und «Vorschau». */
  const payloadOf = (key: string, sure = false): MessageIn => {
    // Ein Anruf hat genau zwei: mich und diese Person (die Richtung tauscht der Server).
    const [toP, ccP, bccP] = mode === 'phone' ? [[person], [], []]
      : kind !== 'mail' ? [to, [], []] : [to, cc, bcc];
    return {
      channel: key,
      to: toP.map((p) => p.object_id), cc: ccP.map((p) => p.object_id),
      bcc: bccP.map((p) => p.object_id),
      about: kind === 'mail'
        ? [...new Set([...(home ? [person.object_id] : []), ...about.map((r) => r.object_id)])] : [],
      subject: theSubject.trim() || null,
      // Ein Rundschreiben setzt die Anrede je Person selbst – eine getippte fällt weg.
      body: kind === 'mail' ? body : body.replace(new RegExp(`^(${hello}|${GREETING}) [^\n]*\n+`), ''),
      at: later ? laterAt(later) : null,
      incoming: calledIn, delivery: kind,
      viewers: viewers && !apart ? viewers.map((p) => p.object_id) : null,
      answers: reply?.id ?? null,
      ...(carries ? {
        documents: documents.map((d) => d.object_id),
        invoice: invoice ? { order: invoice.order.object_id, ...paperBody(invoice), sure } : null,
      } : {}),
      ...(mode === 'email' ? { closing } : {}),
    };
  };
  const send = async (sure = false) => {
    if (!channel || problem) return;
    flush();
    const payload = payloadOf(channel.key, sure);
    setAsked(false);
    // ►►► Jede Nachricht wartet drei Sekunden – Mail, Anruf, Intern; «Rückgängig» holt
    // sie genau so zurück. Eine Regel für alle Wege. ◄◄◄
    const kept = draft;
    // Wie sie danach dasteht – festgehalten, bevor die Eingabe leer ist (sonst stünde dort das Postfach des Hauses, U97).
    const row = {
      title: titleOf({ kind: isNote ? 'note' : mode, ours: !calledIn,
        topic: bare(theSubject) || (carries && invoice ? invoice.word ?? PAPER_WORDS[invoice.paper ?? 'invoice'] : '') }),
      body, from: calledIn ? person.name : joined([channel.mail && !channel.personal ? channel.name : null, me.name]),
      to: mode === 'phone' ? '' : to.length > 3 ? `${to.length} Personen` : to.map((p) => p.name).join(', '),
      sign: apart ? { word: 'Persönlich', tip: 'Im ERP sehen sie nur die Beteiligten, auch kein weiterer Admin' } : signOf({ viewers }, me.object_id),
      internal: mode === 'internal', verb: mode === 'email' ? 'wird gesendet' : 'wird gespeichert',
    };
    clear();
    setError(null);
    setHeld({ draft: kept, row });
    pending.current = { payload, handgriff: kept.handgriff, timer: setTimeout(() => flushRef.current(), UNDO_MS) };
  };
  // Die Sekunden an der wartenden Mail – sie steht im Verlauf, nicht hier.
  const [left, setLeft] = useState(0);
  useEffect(() => {
    if (!held) return;
    const end = Date.now() + UNDO_MS;
    setLeft(Math.ceil(UNDO_MS / 1000));
    const t = setInterval(() => setLeft(Math.max(1, Math.ceil((end - Date.now()) / 1000))), 200);
    return () => clearInterval(t);
  }, [held]);
  const undo = () => {
    const p = pending.current;
    if (!p || !held) return;
    clearTimeout(p.timer);
    pending.current = null;
    restore(held.draft);
    setHeld(null);
    // Erst nach dem Rendern: die Eingabe steht dann wieder offen da.
    setTimeout(() => textRef.current?.focus(), 0);
  };
  const undoRef = useRef(undo);
  undoRef.current = undo;
  const sendingRef = useRef(onSending);
  sendingRef.current = onSending;
  useEffect(() => {
    sendingRef.current(held ? { ...held.row, left, undo: () => undoRef.current() } : null);
  }, [held, left]);
  useEffect(() => () => sendingRef.current(null), []);
  useEffect(() => { if (open) textRef.current?.focus(); }, [open]);

  // **Am Handy schreibt man in einem Blatt** (U56); zu heisst dort zu – der Entwurf bleibt und steht als Zeile da.
  const narrow = useNarrow();
  const close = () => {
    setOpen(false);
    // Nur die Anrede, die von selbst kam, ist kein Entwurf.
    if (to.length === 1 && !withoutGreeting(body, to[0].name, hello).trim()) patch({ body: '' });
  };
  if (!open && (narrow || !body)) {
    const hint = held ? (held.row.verb === 'wird gesendet' ? 'Wird gesendet …' : 'Wird gespeichert …') : body ? `Entwurf: ${body.replace(/\s+/g, ' ').trim()}` : reply ? `Antworten an ${reply.sender.name} …` : record ? 'Notiz, nur intern …' : `Nachricht an ${person.name} …`;
    return (
      <button type="button" data-compose="" disabled={!!held} onClick={() => setOpen(true)}
        style={{ width: '100%', display: 'flex', alignItems: 'center', gap: 10, height: 52,
          padding: '0 10px 0 16px', background: 'var(--bg-1)', border: '1px solid var(--field-line-empty)',
          borderRadius: 'var(--r)', cursor: 'text', textAlign: 'left', font: 'inherit', minWidth: 0 }}>
        {reply ? <Reply size={16} style={{ color: 'var(--fg-3)', flex: 'none' }} />
          : record ? <StickyNote size={16} style={{ color: 'var(--fg-3)', flex: 'none' }} />
          : person.email === null ? <Phone size={16} style={{ color: 'var(--fg-3)', flex: 'none' }} />
          : <Mail size={16} style={{ color: 'var(--fg-3)', flex: 'none' }} />}
        {reply && <MailSign m={reply} />}
        {reply?.topic && <span className="truncate" style={{ flex: '0 1 auto', minWidth: 0, fontSize: 13, fontWeight: 600,
          color: topicColor(reply.topic) }}>{reply.topic}</span>}
        <span className="truncate" style={{ flex: 1, minWidth: 0, fontSize: 14, color: 'var(--fg-3)' }}>{hint}</span>
        <span aria-hidden="true" style={{ width: 36, height: 36, borderRadius: 'var(--r)', flex: 'none',
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
          background: 'var(--bg-dark)', color: '#fff' }}><Send size={16} /></span>
      </button>
    );
  }

  const form = (
    <form className="erp-mail-form" onSubmit={(e) => { e.preventDefault(); void send(); }}
      onKeyDown={(e) => {
        if (e.key === 'Escape' && !body) setOpen(false);
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); void send(); }
      }}
      style={{ background: 'var(--bg-1)', border: '1px solid var(--border-1)', borderRadius: 'var(--r)',
        padding: '12px 16px 14px' }}>
      <ProposalLeft items={draft.lost} />
      {!record && <KindBar value={mode} onPick={pick}
        noMail={person.email === null ? `${person.name} hat keine E-Mail. Trag sie unter «Person» ein, dann geht auch eine Mail.` : null} />}

      {reply && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginTop: 10,
          fontSize: 12, color: 'var(--fg-3)', minWidth: 0 }}>
          <MailSign m={reply} />
          {reply.topic && <span style={{ fontWeight: 600, color: topicColor(reply.topic) }}>{reply.topic}</span>}
          {!edit && <span className="truncate" style={{ minWidth: 0 }}>
            {mode === 'phone' ? `mit ${person.name}`
              : to.length ? `an ${to.map((p) => p.name).join(', ')}` : isNote ? 'Notiz' : SELF}
            {cc.length > 0 && `, Cc ${cc.map((p) => p.name).join(', ')}`}
            {mode === 'email' && channel && `${SEP}von ${channel.label}`}</span>}
          {!edit && <button type="button" onClick={() => setEdit(true)}
            style={{ border: 0, background: 'none', padding: 0, font: 'inherit', fontSize: 12,
              color: 'var(--accent)', cursor: 'pointer' }}>ändern</button>}
          <button type="button" onClick={fresh} aria-label="Neue Nachricht statt Antwort"
            data-tip="Neue Nachricht statt Antwort" data-tip-pos="bottom"
            style={{ ...ICON_BTN, marginLeft: 'auto' }}><X size={14} /></button>
        </div>
      )}
      {(!reply || edit) && (
        <Fields mode={mode} me={me} channel={channel} mails={mails} setChannel={setMailKey}
          person={person} to={to} setTo={setTo} cc={cc} setCc={setCc} bcc={bcc} setBcc={setBcc}
          showCc={showCc} setShowCc={setShowCc} showBcc={showBcc} setShowBcc={setShowBcc}
          subject={subject} setSubject={setSubject} topics={topics} fixed={fixed} locked={locked}
          later={later} setLater={setLater} setDayOff={setDayOff} incoming={incoming} setIncoming={setIncoming}
          delivery={kind} spread={spread} setDelivery={(v) => patch({ delivery: v })} />
      )}
      {/* Eine persönliche Mail, vom Haus aus beantwortet: ab hier lesen alle mit – das soll niemand erst danach merken. */}
      {reply?.personal && mode === 'email' && channel && !channel.personal && (
        <p className="erp-lab" style={{ margin: '8px 0 0' }}>Geht von {channel.label} hinaus: diese Antwort sehen alle im ERP.</p>
      )}
      {channel?.personal && !reply?.personal && <p className="erp-lab" style={{ margin: '8px 0 0' }}>Geht von {channel.label} hinaus: im ERP sehen sie nur die Beteiligten.</p>}
      {reply && !edit && later !== null && <LaterRow mode={mode} later={later} setLater={setLater} setDayOff={setDayOff} />}
      {!carries && kind === 'mail' && <Concerns home={homeChip} about={about} setAbout={(v) => patch({ about: v })} />}
      {carries && (
        <AttachedRows home={homeChip} about={about} setAbout={(v) => patch({ about: v })} documents={documents}
          setDocuments={(v) => patch({ documents: v })}
          invoice={invoice} /* Ohne das Papier ist es eine gewöhnliche Mail – der Vorschlag dafür bleibt offen. */
          setInvoice={(v) => patch(v ? { invoice: v } : { invoice: null, handgriff: undefined })}
          recipients={[...to, ...cc, ...bcc].map((p) => p.object_id)}
          person={{ object_id: person.object_id, name: person.name }} />
      )}
      {viewers !== null && !apart && (
        <ComposerRow label="Vertraulich">
          <LockPeople value={viewers} onChange={(v) => patch({ viewers: v })} creator={me.object_id} />
        </ComposerRow>
      )}
      {mode === 'email' && kind !== 'mail' && <Greeting to={to} hello={hello} />}
      <label htmlFor="msg-body" className="sr-only">Text</label>
      <textarea id="msg-body" ref={textRef} value={body} onChange={(e) => patch({ body: e.target.value })} rows={3}
        className="erp-compose-text"
        // **Die Anrede steht schon da** (T3 Nr. 39) – bei einer Mail an eine Person, änderbar; der
        // Gruss am Schluss steht darunter, ebenso änderbar (`Closing`).
        onFocus={() => { if (!body && mode === 'email' && kind === 'mail' && to.length === 1) patch({ body: greetingFor(to[0].name, hello) }); }}
        placeholder={mode === 'phone' ? 'Was wurde besprochen?'
          : mode === 'internal' ? `${to.length ? 'Frage' : 'Notiz'} zu ${person.name}, nur intern`
            : `Nachricht an ${to[0]?.name ?? person.name} …`}
        style={{ width: '100%', border: 0, outline: 'none', resize: 'vertical', font: 'inherit',
          fontSize: 14, padding: '10px 0', minHeight: 64, background: 'transparent',
          // Das Feld wächst mit dem Text – ein Entwurf steht ganz da.
          fieldSizing: 'content' }} />
      {mode === 'email' && channel?.mail && (
        <Closing value={closing ?? ends?.closing ?? channel.closing ?? ''} signature={channel.signature ?? []}
          onChange={(v) => patch({ closing: v })} />
      )}
      {/* Der Fuss eines Newsletters – fest, wie er hinausgeht (der Link ist je Person). */}
      {mode === 'email' && kind === 'newsletter' && (
        <p style={{ fontSize: 12, color: 'var(--fg-4)', margin: '0 0 10px', cursor: 'default' }}>
          {meta.newsletter.footer} <span style={{ textDecoration: 'underline' }}>{meta.newsletter.unsubscribe}</span></p>
      )}
      {(error || writer.error) && <p role="alert" style={{ color: 'var(--danger)', fontSize: 13, margin: '0 0 8px' }}>{error || writer.error}</p>}
      {asked && error && invoice && (
        <div style={{ margin: '0 0 8px' }}><AnywayButton label="Trotzdem senden" busy={busy || !!problem} onClick={() => void send(true)} /></div>
      )}
      <div className="erp-compose-acts" style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <button type="button" aria-label={mode === 'internal' ? 'Erinnerung' : 'Später'}
          data-tip={mode === 'internal' ? 'Erinnerung' : 'Später senden'}
          onClick={() => setLater(later ? null : 'tomorrow')}
          style={{ width: 36, height: 36, borderRadius: 'var(--r)', border: 0, cursor: 'pointer',
            display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
            background: later ? 'var(--fg-1)' : 'transparent', color: later ? 'var(--bg-1)' : 'var(--fg-3)' }}>
          <Clock size={16} />
        </button>
        {/* Eine persönliche Mail braucht kein Schloss: sie sehen ohnehin nur die Beteiligten. */}
        {!apart && <LockButton value={viewers} onChange={(v) => patch({ viewers: v })} me={me} />}
        {draft.handgriff && (
          <span style={{ fontSize: 12, color: 'var(--fg-3)' }}>aus Vorschlag – mit «{verb}» erledigt</span>
        )}
        {mode === 'email' && channel?.mail && (
          <button type="button" aria-label="Vorschau" data-tip="Vorschau – die Mail, wie sie hinausgeht"
            disabled={busy} onClick={() => (problem ? setError(problem) : void look())} style={TOOL}>
            <Eye size={16} /></button>
        )}
        {/* Nur für eine Mail an bestimmte Leute – ein Rundschreiben trüge sonst Angaben des ersten Empfängers an alle. */}
        {mode === 'email' && kind === 'mail' && channel?.mail && (
          <button type="button" className="erp-linkbtn" disabled={writer.busy} onClick={() => void write()}
            data-tip="Die KI schreibt den Text aus deinen Stichworten und dem Verlauf – gesendet wird nichts"
            style={{ display: 'inline-flex', alignItems: 'center', gap: 6, minHeight: 36 }}>
            <Sparkles size={14} aria-hidden /> {writer.busy ? 'Schreibt …' : 'Entwurf'}</button>
        )}
        {kind === 'mail' && before !== null && !writer.busy && (
          <button type="button" className="erp-linkbtn" onClick={() => { patch({ body: before }); setPrior(null); }}
            style={{ minHeight: 36 }}>Vorheriger Text</button>
        )}
        <span style={{ flex: 1 }} />
        <SendButton mode={mode} verb={verb} problem={problem} busy={busy} />
      </div>
    </form>
  );
  return (
    <>
    {narrow ? <ComposeFrame title={reply ? `Antwort an ${reply.sender.name}` : record ? `Notiz zu ${person.name}` : `Nachricht an ${person.name}`} onClose={close}>{form}</ComposeFrame> : form}
    {preview !== null && <MailPreview html={preview.html} papers={preview.papers} onClose={() => setPreview(null)} />}
    </>
  );
}

/**
 * ►►► **Gruss und Unterschrift** (Entscheid 12): der Gruss vorbelegt aus dem Postfach («Beste Grüsse
 * aus <Ort>») und änderbar – leer heisst kein Gruss; darunter grau die Unterschrift aus den
 * Stammdaten, genau wie die Mail sie setzt (`mail_layout.signature_lines`). ◄◄◄
 */
function Closing({ value, signature, onChange }: {
  value: string; signature: string[]; onChange: (v: string) => void;
}) {
  return (
    <div style={{ padding: '0 0 10px', fontSize: 14 }}>
      <label htmlFor="msg-closing" className="sr-only">Gruss</label>
      <input id="msg-closing" value={value} maxLength={80} onChange={(e) => onChange(e.target.value)}
        placeholder="Ohne Gruss" data-tip="Gruss am Schluss – änderbar"
        style={{ width: '100%', border: 0, outline: 'none', font: 'inherit', fontSize: 14,
          padding: '2px 0', background: 'transparent' }} />
      {signature.length > 0 && (
        <div data-tip="Unterschrift aus den Stammdaten" style={{ marginTop: 6, fontSize: 12,
          lineHeight: '18px', color: 'var(--fg-3)', cursor: 'default' }}>
          {signature.map((l, i) => <div key={i} style={i === 0 ? { fontWeight: 600 } : undefined}>{l}</div>)}
        </div>
      )}
    </div>
  );
}

/** **Die Papiere der Mail ohne Nummer** – Rechnung, Offerte, Anzahlungs- oder Teilrechnung (E4), Gutschrift,
 *  Mahnung und – beim Storno und beim Ersetzen – alle ihre Papiere (E5a). */
async function paperPreview(i: InvoiceDraft): Promise<string[]> {
  const { paper, service_from, service_to, valid_until, percent, amount, credit, cancel, replace, reference, reminder } = paperBody(i);
  const nr = i.order.object_id;
  if (paper === 'cancel' && cancel) return ((await api.cancelPreview(nr, cancel)).papers ?? []).map((p) => p.html);
  if (paper === 'replace' && replace) return (await api.replacePreview(nr, replace)).papers.map((p) => p.html);
  const one = paper === 'offer' ? api.offerPreview(nr, { valid_until })
    : paper === 'deposit' || paper === 'partial' ? api.partPreview(nr, paper, { percent, amount, service_from, service_to, reference, sure: false })
      : paper === 'credit' && credit ? api.creditPreview(nr, credit)
        : paper === 'reminder' && reminder ? api.reminderPreview(nr, reminder)
          : api.invoicePreview(nr, { service_from, service_to, reference });
  return [(await one).html];
}

/** Ein Werkzeug in der Leiste der Eingabe – Symbol, Name im Hover. */
const TOOL = { width: 36, height: 36, borderRadius: 'var(--r)', border: 0, cursor: 'pointer',
  display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
  background: 'transparent', color: 'var(--fg-3)' } as const;
