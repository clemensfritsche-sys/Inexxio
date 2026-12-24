'use client';

/**
 * ►►► **Der Tag – Einträge und das EINE Werkzeug «Erfassen».** ◄◄◄
 *
 * Ein Tag besteht aus Einträgen: Stempel (Kommen grün, Gehen rot) und höchstens eine
 * Absenz. Eine Änderung steht an ihrer Zeile («geändert», «nachgetragen», «durch …»,
 * Einzelheiten im Hover). «Erfassen» füllt den Tag: Kommen/Gehen mit Uhrzeit, eine Pause von–bis
 * (EIN Aufruf, der Server schreibt «Gehen» und «Kommen» zusammen) oder eine Absenzart – ganzer Tag
 * oder Stunden. Eine nicht gestempelte Mindestpause steht als «Pause abgezogen» im Tag. **Ob es geht und was es bewirkt, sagt der Server**
 * (`/entries/preview`, dieselbe Regel wie beim Speichern) – die Oberfläche rechnet nichts nach.
 */
import { parseClock } from '@/lib/clock';
import { useState } from 'react';
import {
  Calendar, CalendarRange, Check, ChevronDown, Clock, Coffee, FileCheck, LogIn, LogOut, Pencil, Plus, Undo2,
  Upload, X,
} from 'lucide-react';
import { ErrorText, InfoHint, Quiet } from '@/components/erp/hints';
import { IconSwitch } from '@/components/erp/controls';
import { Row, StatusDot } from '@/components/erp/fields';

/** Der Punkt des Stempels (grün Kommen, rot Gehen) steht vor dem Wort. */
const STAMP_DOT = { marginRight: 8, verticalAlign: 1 };
import { StageAction } from '@/components/erp/ui/action';
import { LedgerRow } from '@/components/erp/ui/ledger';
import { api, assetUrl } from '@/lib/api';
import { useDebouncedQuery } from '@/lib/queries';
import { NOTHING, day as dayText, dayShort, dayTitle } from '@/lib/when';
import type { EntryPreview, TimeAbsence, TimeDay, TimeEntryIn, TimeStamp, TimeView } from '@/types';
import {
  ArtChoice, IconButton, Pill, QuietButton, ROW_FORM, TimeDate, TimeField, hm,
  parseHm, sgn, timeIcon, vacationText,
} from './time-ui';
import { DayWork } from './time-work';
import { SEP, joined } from '@/lib/words';

/** Was im Werkzeug «Erfassen» gerade steht. */
export interface Capture {
  day: string;
  what: string | null;
  scope: 'full' | 'hours';
  time: string;
  /** Pause: ihr Ende (Beginn = `time`). */
  to: string;
  dur: string;
  until: string;
  /** Unfall: der Unfalltag («JJJJ-MM-TT»), vorbelegt mit dem Beginn. */
  event: string;
}

/** Die Absenz, die einen Unfalltag trägt (`domain/timekeeping.ACCIDENT`). */
const ACCIDENT = 'unfall';

/** **Ein Satz je Art** (Soll Lohn 2b §1.0.3): im Lohn zählen Kalendertage – bei Krankheit,
 *  Unfall und unbezahltem Urlaub gehört das Wochenende am Ende dazu, wenn es im Zeugnis bzw. in der Abmachung
 *  steht. Bei der bezahlten Absenz: wofür sie auch da ist (OR 329h, 329i – keine eigenen Arten). */
const HINT: Record<string, string> = {
  krank: 'Bis zum letzten Tag laut Arztzeugnis, auch wenn es ein Sonntag ist.',
  unfall: 'Bis zum letzten Tag laut Arztzeugnis, auch wenn es ein Sonntag ist.',
  unbezahlt: 'Bis zum letzten Tag laut Abmachung, auch wenn es ein Sonntag ist.',
  bezahlt: 'Auch für ein krankes Kind (höchstens 3 Tage je Fall) und den Betreuungsurlaub – ihn meldet das Büro bei der Ausgleichskasse an.',
};

type Preview = EntryPreview;

function captureFor(day: string, what: string | null = null): Capture {
  return { day, what, scope: 'full', time: '', to: '', dur: '', until: day, event: day };
}

/** Werkzeug → Eingang des Servers. */
function captureEntry(c: Capture): TimeEntryIn | null {
  if (!c.what) return null;
  if (c.what === 'in' || c.what === 'out') return { kind: c.what, day: c.day, time: c.time.trim() };
  if (c.what === 'pause') return { kind: 'pause', day: c.day, time: c.time.trim(), until_time: c.to.trim() };
  const until = c.until || null;
  const minutes = c.scope === 'hours' ? parseHm(c.dur) : null;
  if (!until || (c.scope === 'hours' && minutes == null)) return null;
  const event = c.what === ACCIDENT ? { event_day: c.event || c.day } : {};
  return { kind: 'absence', art: c.what, day: c.day, until, minutes, ...event };
}

function StampRow({ s, editable, onSave, onVoid }: {
  s: TimeStamp; editable: boolean;
  onSave: (time: string) => Promise<string | null>; onVoid: () => void;
}) {
  const [edit, setEdit] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const label = s.kind === 'in' ? 'Kommen' : 'Gehen';
  if (edit != null) {
    const ok = parseClock(edit) != null;
    const save = async () => { const e = await onSave(edit); if (e) setErr(e); else setEdit(null); };
    return (
      <div style={{ display: 'grid', gap: 8 }}>
        <div style={ROW_FORM}>
          <TimeField id={`st-${s.id}`} name="time" label={label} value={edit} onChange={(v) => { setEdit(v); setErr(null); }}
            info="Bleibt die Zeit gleich, ändert sich nichts." bad={!ok} clock placeholder="z. B. 13:40" width={120}
            onEnter={ok ? save : undefined} />
          <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={!ok} onClick={save}>
            <Check size={15} />Übernehmen</button>
          <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onVoid}
            data-tip="Wird festgehalten, nicht gelöscht"><Undo2 size={14} />Zurücknehmen</button>
        </div>
        {err && <ErrorText msg={err} />}
      </div>
    );
  }
  const m = s.mark;
  return (
    <LedgerRow ident={<><StatusDot color={s.kind === 'in' ? 'var(--success)' : 'var(--danger)'} style={STAMP_DOT} />{label}</>}
      actions={editable ? <IconButton icon={Pencil} label="Stempel korrigieren" onClick={() => setEdit(s.time)} /> : undefined}
      date={m ? <Pill tone="neutral" label={m.label} tip={m.tip}
        icon={m.kind === 'changed' ? Pencil : m.kind === 'added' ? Plus : undefined} /> : undefined}
      amount={s.time} />
  );
}

/** Die Überschrift des Tags – dorthin geht es nach dem Erfassen (`time-card`). */
export const DAY_HEAD = 'time-day';

/**
 * **«Ende ändern»** – eine Absenz bekommt ein neues Ende (kürzer oder länger). Ob es geht und
 * was es bewirkt, sagt der Server mit derselben Regel (`/entries/preview`); geprüft wird die
 * Abschluss nur an den Tagen, die sich ändern. Steht nur da, wenn der Server `end_from` gibt.
 */
function EndEdit({ a, person, onSave, onClose }: {
  a: TimeAbsence; person: number;
  onSave: (until: string) => Promise<string | null>; onClose: () => void;
}) {
  const [until, setUntil] = useState(a.until);
  const [err, setErr] = useState<string | null>(null);
  const changed = !!until && until !== a.until;
  const preview = useDebouncedQuery({
    name: 'time-end', what: 'Vorschau der Zeiterfassung',
    input: changed ? { person, entry: { kind: 'absence' as const, replaces_id: a.id, until } } : null,
    ask: (i, req) => api.timePreview(i.person, i.entry, req),
  });
  const p = changed ? preview.data ?? null : null;
  const problem = err ?? p?.problem ?? null;
  const ready = changed && !!p && !p.problem;
  const save = async () => { if (until && ready) { const e = await onSave(until); if (e) setErr(e); else onClose(); } };
  return (
    <div style={{ display: 'grid', gap: 8 }}>
      <div style={ROW_FORM}>
        <TimeDate name="until" label="Neues Ende" required value={until}
          onChange={(v) => { setUntil(v); setErr(null); }}
          info={a.end_note ?? 'Kürzer oder länger – der Beginn bleibt.'} onEnter={ready ? () => void save() : undefined} />
        <button type="button" className="erp-actbtn erp-actbtn-primary" disabled={!ready} onClick={save}>
          <Check size={15} />Übernehmen</button>
        <IconButton icon={X} label="Abbrechen" onClick={onClose} />
      </div>
      {problem && <ErrorText msg={problem} />}
      {ready && p && <Row k="Danach" v={`${dayShort(a.day)}–${dayShort(until)}${SEP}${p.workdays} Arbeitstage${SEP}${hm(p.minutes)} h`} />}
    </div>
  );
}

function AbsenceRow({ a, view, onVoid, onProof, onEnd, onCut }: {
  a: TimeAbsence; view: TimeView; onVoid: () => void; onProof: () => void;
  onEnd: (until: string) => Promise<string | null>; onCut: (until: string) => void;
}) {
  const [editEnd, setEditEnd] = useState(false);
  const art = view.vocab.arts.find((x) => x.key === a.art);
  const Icon = timeIcon(art?.icon ?? '');
  const multi = a.day !== a.until;
  // Ein Arztzeugnis ist nur auf Verlangen nötig – nachreichen lässt es sich an jeder Absenz mit Nachweis.
  const proof = art?.proof
    ? (a.proof_url
      ? <a href={assetUrl(a.proof_url)} target="_blank" rel="noreferrer"><Pill tone="done" label={art.proof} icon={FileCheck} tip="Nachgereicht – öffnen" /></a>
      : <span style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
          {/* «fehlt» erst ab dem Tag, ab dem er nötig ist – hochladen geht schon vorher. */}
          {a.proof_missing && <Pill tone="pending" label={`${art.proof} fehlt`} />}
          <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={onProof}
            style={{ height: 24, padding: '0 9px', fontSize: 11.5 }}
            data-tip="Scannen oder als Datei – wird ein Dokument, jederzeit nachreichbar">
            <Upload size={12} />{art.proof} nachreichen
          </button>
        </span>)
    : null;
  // Begann sie im abgeschlossenen Teil, ist «Zurücknehmen» der offene Teil: das Ende auf `end_from`.
  const cut = !a.can_void && a.end_from != null && a.end_from < a.until ? a.end_from : null;
  if (editEnd) return <EndEdit a={a} person={view.person_object_id} onSave={onEnd} onClose={() => setEditEnd(false)} />;
  const actions = (a.can_void || cut || a.end_from) ? <>
    {a.end_from && <IconButton icon={CalendarRange} label="Ende ändern" onClick={() => setEditEnd(true)} />}
    {a.can_void && <IconButton icon={Undo2} label="Zurücknehmen – wird festgehalten, nicht gelöscht" onClick={onVoid} />}
    {cut && <IconButton icon={Undo2} label={`Offenen Teil zurücknehmen – Ende auf den ${dayText(cut)}. ${a.end_note ?? ''}`.trim()}
      onClick={() => onCut(cut)} />}
  </> : undefined;
  // Der Nachweis steht in eigener Zeile: neben Datum, Knöpfen und Stunden ragte er am Handy über den Rand.
  return (<div style={{ display: 'grid', gap: 8 }}>
    <LedgerRow
      ident={<span data-tip={art ? `${art.effect_label}: ${art.effect_tip}` : undefined} style={{ cursor: 'help' }}>
        <Icon size={13} style={{ display: 'inline', verticalAlign: -2, marginRight: 8, color: 'var(--fg-3)' }} />
        {art?.label ?? a.art}{a.note ? `${SEP}${a.note}` : ''}</span>}
      meta={joined([multi ? `${dayShort(a.day)}–${dayShort(a.until)}` : '',
        a.event_day && a.event_day !== a.day ? `Unfall vom ${dayShort(a.event_day)}` : '']) || undefined}
      actions={actions}
      date={a.replaces ? <Pill tone="neutral" label="ersetzt" icon={Undo2} tip={a.replaces} /> : undefined}
      amount={`${hm(a.minutes_on_day)} h`} />
    {proof && <div>{proof}</div>}
  </div>
  );
}

function CaptureTool({ view, d, cap, setCap, onSubmit, preview }: {
  view: TimeView; d: TimeDay; cap: Capture; setCap: (c: Capture | null) => void;
  onSubmit: (entry: TimeEntryIn) => Promise<string | null>; preview: Preview | null;
}) {
  const [err, setErr] = useState<string | null>(null);
  const stamps = !d.future && !d.stamps_locked ? [
    { value: 'in', label: 'Kommen', icon: LogIn }, { value: 'out', label: 'Gehen', icon: LogOut },
    { value: 'pause', label: 'Pause', icon: Coffee },
  ] : [];
  const arts = d.workday && !d.absences_locked ? view.vocab.arts.map((a) => ({ value: a.key, label: a.label, icon: timeIcon(a.icon) })) : [];
  const options = [...stamps, ...arts];
  const sel = options.find((o) => o.value === cap.what);
  const isStamp = cap.what === 'in' || cap.what === 'out';
  const isPause = cap.what === 'pause';
  const pauseReady = parseClock(cap.time) != null && parseClock(cap.to) != null;
  const entry = captureEntry(cap);
  const problem = err ?? preview?.problem ?? null;
  const set = (patch: Partial<Capture>) => { setErr(null); setCap({ ...cap, ...patch }); };
  const submit = async () => { if (entry) { const e = await onSubmit(entry); if (e) setErr(e); } };
  const vac = preview?.vacation_after != null ? vacationText(preview.vacation_after, view.day_soll) : null;
  const art = view.vocab.arts.find((a) => a.key === cap.what);
  return (
    <div style={{ display: 'grid', gap: 12, paddingTop: 12, borderTop: '1px solid var(--border-1)' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{ font: '600 13.5px var(--font-body)' }}>Erfassen{sel && <>{SEP}<span style={{ color: 'var(--accent-ink)' }}>{sel.label}</span></>}</span>
        <InfoHint text={view.vocab.texts.capture} />
        <span style={{ flex: 1 }} />
        <IconButton icon={ChevronDown} label="Schliessen" onClick={() => setCap(null)} />
      </div>
      {options.length ? <ArtChoice value={cap.what} options={options} onChange={(v) => set({ what: v })} />
        : <Quiet>An diesem Tag lässt sich nichts erfassen.</Quiet>}
      {isStamp && (
        <div style={ROW_FORM}>
          <TimeField id="cap-time" name="time" label="Uhrzeit" value={cap.time} onChange={(v) => set({ time: v })}
            bad={parseClock(cap.time) == null} clock placeholder="z. B. 13:40" width={120}
            onEnter={!problem && parseClock(cap.time) != null ? submit : undefined} />
          <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={submit}
            disabled={parseClock(cap.time) == null || !!problem}><Plus size={15} />Erfassen</button>
        </div>
      )}
      {isPause && (
        <div style={ROW_FORM}>
          <TimeField id="cap-from" name="time" label="Von" value={cap.time} onChange={(v) => set({ time: v })}
            bad={parseClock(cap.time) == null} clock placeholder="z. B. 12:00" width={110} />
          <TimeField id="cap-to" name="until_time" label="Bis" value={cap.to} onChange={(v) => set({ to: v })}
            bad={parseClock(cap.to) == null} clock placeholder="z. B. 12:45" width={110} info={view.vocab.texts.pause}
            onEnter={!problem && pauseReady ? submit : undefined} />
          <button type="button" className="erp-actbtn erp-actbtn-primary" onClick={submit}
            disabled={!pauseReady || !!problem}><Plus size={15} />Erfassen</button>
        </div>
      )}
      {art && (
        <>
          <div style={ROW_FORM}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="kt-f-label" style={{ display: 'inline-flex', gap: 5, alignItems: 'center' }}>
                Umfang<InfoHint text={`${view.vocab.texts.scope} Tagessoll: ${hm(d.soll)} h.`} /></span>
              <IconSwitch value={cap.scope} onChange={(v) => set({ scope: v })} labelActiveOnly options={[
                { value: 'full', label: 'Ganzer Tag', icon: Calendar }, { value: 'hours', label: 'Stunden', icon: Clock },
              ]} />
            </div>
            {cap.scope === 'hours' && (
              <TimeField id="cap-dur" name="minutes" label="Dauer pro Tag" value={cap.dur} onChange={(v) => set({ dur: v })}
                bad={parseHm(cap.dur) == null} placeholder="H:MM" width={110} />
            )}
            <TimeDate name="until" label="Bis" required value={cap.until} onChange={(until) => set({ until })}
              info={view.vocab.texts.until} />
            {cap.what === ACCIDENT && (
              <TimeDate name="event_day" label="Unfalltag" required value={cap.event} max={cap.day}
                onChange={(event) => set({ event })}
                info="Der Tag, an dem der Unfall geschah – nie nach dem Beginn. Ein Unfall am Samstag, Absenz ab Montag: der Samstag. Die Wartetage im Lohn zählen ab ihm." />
            )}
          </div>
          {HINT[art.key] && <Quiet>{HINT[art.key]}</Quiet>}
          {problem && <ErrorText msg={problem} />}
          {preview && !preview.problem && (
            <div style={{ display: 'grid', gap: 6 }}>
              {preview.replaces && <Row k="Ersetzt" v={preview.replaces}
                hint="Die neue Absenz gilt an diesen Tagen. Ferientage, an denen man krank war, kommen zurück." />}
              <Row k="Wirkung" v={art.effect_label} hint={art.effect_tip} />
              <Row k={`Arbeitstage${SEP}Stunden`} v={`${preview.workdays}${SEP}${hm(preview.minutes)} h`}
                hint="Nur Arbeitstage gemäss Vertrag; Feiertage am Standort zählen nicht." />
              {preview.account_after != null && (
                <Row k="Stundenkonto danach" v={`${sgn(preview.account_after)} h`}
                  hint="Der Stand bis gestern, minus jede geplante Kompensation. Unter null heisst: diese Stunden sind nachzuholen." />
              )}
              {vac && ((art.effect !== 'fulfilled' && art.effect !== 'comp') || preview.replaces) && (
                <Row k="Ferien danach" v={`${vac.h} ${vac.d}`}
                  hint={preview.vacation_after! < 0 ? 'Mehr als der Anspruch dieses Jahres – erlaubt, es geht vom nächsten Jahr ab.'
                    : 'Frei am Ende des Jahres, wenn diese Absenz gilt.'} />
              )}
            </div>
          )}
          {preview?.proof && (
            <Row k={preview.proof} v="nötig"
              hint="Nach dem Erfassen am Eintrag nachreichen – gescannt oder als Datei, er wird ein Dokument." />
          )}
          <StageAction icon={Plus} label="Erfassen" disabled={!entry || !!problem || !preview || !preview.workdays}
            onClick={submit} />
        </>
      )}
      {(isStamp || isPause) && problem && <ErrorText msg={problem} />}
    </div>
  );
}

export function TimeDayDetail({ view, d, cap, setCap, preview, onEntry, onProof, onAssigned }: {
  view: TimeView; d: TimeDay; cap: Capture | null; setCap: (c: Capture | null) => void;
  preview: Preview | null;
  onEntry: (entry: TimeEntryIn) => Promise<string | null>;
  onProof: (absence: TimeAbsence) => void;
  /** Zeit zugeordnet (`time-work`) – die neue Ansicht. */
  onAssigned: (view: TimeView) => void;
}) {
  const hints = d.hints.filter((h) => h !== 'open' && h !== 'proof')
    .map((h) => view.vocab.hints.find((x) => x.key === h)).filter((h) => !!h);
  const hintInfo = hints.some((h) => h?.key !== 'empty') ? view.vocab.texts.limits : null;
  // Stempel schliessen für die Person nach 7 Tagen, für die Administration mit dem Lohn – wie Absenzen (`stamps_locked` · `absences_locked`).
  const editable = !d.stamps_locked && !d.future;
  const canCapture = editable || (!d.absences_locked && d.workday);
  // Was ohne eigenes Formular geschieht (Zurücknehmen), meldet sich hier – nie still.
  const [err, setErr] = useState<string | null>(null);
  const act = (e: TimeEntryIn) => { setErr(null); onEntry(e).then(setErr); };
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      <div id={DAY_HEAD} style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <span style={{ font: '600 14px var(--font-body)', color: 'var(--fg-1)' }}>{dayTitle(d.day)}</span>
        {hints.map((h) => h && <Pill key={h.key} tone={h.tone === 'danger' ? 'danger' : 'pending'}
          label={h.label} icon={timeIcon(h.icon)} />)}
        {hintInfo && <InfoHint text={hintInfo} />}
      </div>
      {(d.locked || d.stamps_locked) && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: 'var(--fg-3)' }}>
          {d.locked ? 'Abgeschlossen – korrigiert wird mit einer Buchung'
            : 'Stempel trägt nur noch die Administration nach – eine Absenz geht bis zur Lohnabrechnung'}
          <InfoHint text={view.vocab.texts.locked} />
        </div>
      )}
      {!d.workday && !d.stamps.length && <Quiet>{d.holiday ? `${d.holiday} – Feiertag am Standort.` : 'Kein Arbeitstag.'}</Quiet>}
      {d.workday && d.future && !d.absence && <Quiet>Noch nichts erfasst.</Quiet>}
      {(d.stamps.length > 0 || d.open || d.absence) && (
        <div style={{ display: 'grid', gap: 10 }}>
          {d.stamps.map((s) => (
            <div key={s.id} style={{ display: 'grid', gap: 10 }}>
              <StampRow s={s} editable={editable}
                onSave={(time) => onEntry({ kind: s.kind, replaces_id: s.id, time })}
                onVoid={() => act({ kind: 'void', replaces_id: s.id })} />
              {/* «Gehen» fehlt – direkt unter dem Kommen, zu dem es gehört. */}
              {s.missing_out && (
                <LedgerRow ident={<><StatusDot color="var(--danger)" style={STAMP_DOT} />Gehen</>}
                  actions={editable ? <IconButton icon={Plus} label="Erfassen" onClick={() => setCap(captureFor(d.day, 'out'))} /> : undefined}
                  date={<Pill tone="pending" label="fehlt" />} amount={<span style={{ color: 'var(--fg-4)' }}>{NOTHING}</span>} />
              )}
            </div>
          ))}
          {d.pause_deducted > 0 && (
            <LedgerRow ident={<span style={{ display: 'inline-flex', gap: 5, alignItems: 'center' }}>
              Pause abgezogen<InfoHint text={view.vocab.texts.pause} /></span>}
              amount={`−${hm(d.pause_deducted)} h`} />
          )}
          {d.absence && <AbsenceRow a={d.absence} view={view}
            onVoid={() => act({ kind: 'void', replaces_id: d.absence!.id })}
            onEnd={(until) => onEntry({ kind: 'absence', replaces_id: d.absence!.id, until })}
            onCut={(until) => act({ kind: 'absence', replaces_id: d.absence!.id, until })}
            onProof={() => onProof(d.absence!)} />}
        </div>
      )}
      {err && <ErrorText msg={err} />}
      <DayWork person={view.person_object_id} month={view.month} d={d} onAssigned={onAssigned} />
      {cap && cap.day === d.day
        ? <CaptureTool view={view} d={d} cap={cap} setCap={setCap} preview={preview}
            onSubmit={(entry) => onEntry(entry)} />
        : canCapture && <QuietButton icon={Plus} label="Erfassen" onClick={() => setCap(captureFor(d.day))} />}
    </div>
  );
}

/** Die Vorschau zum Werkzeug – nachgeladen, sobald eine Eingabe ruht (`useDebouncedQuery`). */
export function usePreview(person: number, cap: Capture | null): Preview | null {
  const entry = cap ? captureEntry(cap) : null;
  const unclocked = !!entry && (entry.kind === 'in' || entry.kind === 'out' || entry.kind === 'pause')
    && (parseClock(entry.time ?? '') == null
      || (entry.kind === 'pause' && parseClock(entry.until_time ?? '') == null));
  const input = entry && !unclocked ? { person, entry } : null;
  const preview = useDebouncedQuery({
    name: 'time', input, what: 'Vorschau der Zeiterfassung',
    ask: (i, req) => api.timePreview(i.person, i.entry, req),
  });
  return input ? preview.data ?? null : null;
}
