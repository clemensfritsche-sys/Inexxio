'use client';

/**
 * ►►► **Zeiterfassung – EINE Karte im Personendatensatz.** ◄◄◄
 *
 * Wischknopf (Kommen ↔ Gehen, mit dem Tag als Fortschritt), drei Kennzahlen (Stundenkonto ·
 * Ferien · Vertrag, aufklappbar), darunter Monat und Tag. Sichtbar nur im eigenen
 * Datensatz und für den Admin (der Server prüft es, `time_book.may_see`). Jede Handlung
 * antwortet mit der neuen Ansicht – es gibt keinen zweiten Zustand im Browser.
 *
 * **Nur online**: ohne Netz wird nichts gespeichert, ein Satz sagt es.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';
import { ChevronDown, ChevronRight, Clock } from 'lucide-react';
import { Card, TodoChip } from '@/components/erp/detail-frame';
import { ErrorText, InfoHint, Quiet } from '@/components/erp/hints';
import { ApiError, api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { todoChanged } from '@/lib/todo';
import { jumpTo } from '@/lib/jump';
import { type Direction, SWIPE_WAIT, swipeTruth } from '@/lib/swipe';
import type { TimeAbsence, TimeDay, TimeEntryIn, TimeView, TodoItem } from '@/types';
import { DraftSheet } from '@/components/erp/document-draft';
import { TimeCalendar } from './time-calendar';
import { Bookings } from './time-contracts';
import { type Capture, DAY_HEAD, TimeDayDetail, usePreview } from './time-day';
import { TimeSwipe } from './time-swipe';
import { TimeOrders } from './time-orders';
import { daysLabel, hm, hours, sgn, vacationText } from './time-ui';
import { tell } from '@/lib/notice';
import { useAction } from '@/lib/use-action';
import { Skeleton } from '../skeleton';
import { SEP } from '@/lib/words';

const OFFLINE = 'Keine Verbindung – nicht gespeichert. Bitte erneut versuchen, sobald das Netz da ist.';

/** Hat der Server geantwortet? Sonst weiss niemand, ob es geschah. */
const answered = (e: unknown) => e instanceof ApiError && e.code !== 'offline' && e.code !== 'unsure';

/** Der Satz des Servers – ohne Netz der eigene Satz, was nun zu tun ist. */
function message(e: unknown, offline: string): string {
  return e instanceof ApiError && e.code !== 'offline' ? e.message : offline;
}

function shiftMonth(month: string, step: number): string {
  const [y, m] = month.split('-').map(Number);
  const d = new Date(y, m - 1 + step, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

/** Eine Kennzahl – Beschriftung wie ein Feld im Konto, darunter die Zahl. */
function Figure({ label, info, children, color }: {
  label: string; info: string; children: React.ReactNode; color?: string;
}) {
  return (
    <div style={{ minWidth: 0 }}>
      <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--fg-3)', display: 'flex', alignItems: 'center', gap: 5 }}>
        {label}<InfoHint text={info} /></div>
      <div className="tabular-nums" style={{ font: '600 18px var(--font-display)', color: color ?? 'var(--fg-1)',
        marginTop: 6, lineHeight: 1.3 }}>{children}</div>
    </div>
  );
}

/** «12» oder «2.5» – Tage aus Minuten (Tagessoll des Vertrags). */
function daysOf(min: number, daySoll: number): string {
  const d = Math.round((min / daySoll) * 10) / 10;
  return `${d < 0 ? '−' : ''}${Math.abs(d).toFixed(1).replace(/\.0$/, '')}`;
}

/** **Die Ferien des Jahres** – «12 Tage frei», darunter Anspruch · bezogen · geplant und der Übertrag
 *  aus dem Vorjahr; in Tagen (Tagessoll), die Stunden im Hover. Gerechnet am Server
 *  (`TimeView.vacation_year`): am 1. Januar steht der ganze Anspruch da, bei Ein- oder Austritt anteilig. */
function VacationFigure({ view }: { view: TimeView }) {
  const y = view.vacation_year;
  const soll = view.day_soll;
  if (!y || !soll) {
    const vac = vacationText(view.vacation, soll);
    return (
      <Figure label="Ferien" info={view.vocab.texts.vacation} color={view.vacation < 0 ? 'var(--danger)' : undefined}>
        {vac.h} <span style={{ color: 'var(--fg-3)', fontWeight: 500, fontSize: 14 }}>{vac.d}</span></Figure>
    );
  }
  const parts = [`${daysOf(y.entitled, soll)} Tage Anspruch`, `${daysOf(y.used, soll)} bezogen`,
    y.planned ? `${daysOf(y.planned, soll)} geplant` : '', y.booked ? `${y.booked > 0 ? '+' : ''}${daysOf(y.booked, soll)} gebucht` : '']
    .filter(Boolean);
  const tip = `${hm(y.free)} h frei${SEP}Anspruch ${hm(y.entitled)} h${SEP}bezogen ${hm(y.used)} h${SEP}geplant ${hm(y.planned)} h`
    + `${y.carry ? `${SEP}Übertrag ${sgn(y.carry)} h` : ''}. Bei Ein- oder Austritt im Jahr anteilig.`;
  return (
    <Figure label={`Ferien ${y.year}`} info={view.vocab.texts.vacation} color={y.free < 0 ? 'var(--danger)' : undefined}>
      <span data-tip={tip}>{daysOf(y.free, soll)} Tage frei</span>
      <span style={{ display: 'block', color: 'var(--fg-3)', fontWeight: 500, fontSize: 12.5, fontFamily: 'var(--font-body)' }}>
        {parts.join(SEP)}{y.carry ? ` (inkl. ${daysOf(y.carry, soll)} Tage Übertrag aus ${y.year - 1})` : ''}</span>
    </Figure>
  );
}

/** **Überzeit im Jahr** (ArG Art. 12) – geleistete Arbeit über 45 h je Woche, höchstens 170 h im
 *  Jahr; gerechnet am Server wie im Lohn. Frühere Jahre im Hover. */
function Overtime({ view }: { view: TimeView }) {
  const years = view.overtime ?? [];
  const now = years[years.length - 1];
  if (!now) return null;
  const over = now.minutes > now.max_minutes;
  const tip = [
    'Stunden über 45 h je Woche (gestempelt, ohne Absenzen), die Woche im Jahr ihres Sonntags – '
      + 'im Lohn mit 25 % Zuschlag, wenn ausbezahlt.',
    ...years.slice(0, -1).map((y) => `${y.year}: ${hours(y.minutes)} h`),
  ].join(SEP);
  return (
    <Figure label={`Überzeit ${now.year}`} info={tip} color={over ? 'var(--danger)' : undefined}>
      {hours(now.minutes)} h <span style={{ color: 'var(--fg-3)', fontWeight: 500, fontSize: 14 }}>
        von höchstens {hours(now.max_minutes)} h</span>
    </Figure>
  );
}

export function TimeCard({ person, todo }: {
  person: number;
  /** Was in der Zeiterfassung zu tun ist – die Zahl neben dem Titel. */
  todo?: TodoItem[];
}) {
  const [month, setMonth] = useState<string | undefined>(undefined);
  const [sel, setSel] = useState<string | null>(null);
  const [cap, setCap] = useState<Capture | null>(null);
  const [open, setOpen] = useState(false);
  const { busy, error: swipeErr, setError: setSwipeErr, run } = useAction();
  /** Ein Satz ohne Fehler (zweiter Wisch, der nichts geschrieben hat). */
  const [notice, setNotice] = useState<string | null>(null);
  const preview = usePreview(person, cap);
  // ►►► **Gelesen wie alles im ERP: eine Query** (`qk.time`). ◄◄◄ Die Antwort einer Handlung
  // ist die neue Ansicht und geht in den Cache; jede Änderung an der Zeiterfassung lädt nach
  // (`feed.TOUCHES`). Der Monat ist Teil des Schlüssels – eine späte Antwort zeigt keinen alten.
  const qc = useQueryClient();
  const { data: view, error: loadError } = useQuery({
    queryKey: qk.time(person, month),
    queryFn: ({ signal }) => api.timeView(person, month, { signal }),
    placeholderData: keepPreviousData,
    meta: { what: 'Zeiterfassung' },
  });
  const loadErr = loadError ? message(loadError, OFFLINE) : null;
  const show = useCallback((v: TimeView) => qc.setQueryData(qk.time(person, month), v),
    [qc, person, month]);
  // Der gewählte Tag bleibt, solange er im gezeigten Monat liegt; sonst der Vorschlag des
  // Servers (heute bzw. der jüngste offene Tag) oder der erste Tag des Monats.
  // Beim Öffnen: liegt der Tag, an dem etwas fehlt, im Vormonat, zeigt der Kalender den Vormonat.
  const opened = useRef(false);
  // Beim Blättern bleibt der Tag, an dem gerade eine Absenz erfasst wird – ihr «Bis» liegt oft im nächsten Monat.
  const held = useRef<TimeDay | null>(null);
  const capturing = cap?.day ?? null;
  useEffect(() => {
    if (!view) return;
    if (!opened.current) {
      opened.current = true;
      if (!view.days.some((d) => d.day === view.default_day)) setMonth(view.default_day.slice(0, 7));
    }
    setSel((s) => {
      if (s && (s === capturing || view.days.some((d) => d.day === s))) return s;
      return view.days.some((d) => d.day === view.default_day) ? view.default_day : view.days[0]?.day ?? null;
    });
  }, [view, capturing]);

  // Kam der Wisch doch noch an (der Server war nur langsam), gilt der Satz «Nicht gestempelt» nicht mehr – wer ihm
  // folgte, stempelte das Gegenteil.
  const tried = useRef<Direction | null>(null);
  useEffect(() => {
    if (view && tried.current && swipeTruth(tried.current, view).ok) setSwipeErr(null);
  }, [view, setSwipeErr]);

  const swipe = async () => {
    if (!view || busy) return;
    setNotice(null);
    const key = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    const direction = view.present_since ? 'out' : 'in';
    tried.current = direction;
    const wait = () => ({ signal: AbortSignal.timeout(SWIPE_WAIT) });
    await run(async () => {
      try {
        const v = await api.timeSwipe(person, direction, key, view.month, wait());
        show(v);
        setNotice(v.notice ?? null);
      } catch (e) {
        if (answered(e)) throw e;
        // Keine Antwort: nicht raten, nicht wiederholen – nachlesen, was gilt (`lib/swipe`).
        const v = await api.timeView(person, view.month, wait())
          .catch((why: unknown) => { tell('Zeiterfassung')(why); return null; });
        if (v) show(v);
        const truth = swipeTruth(direction, v);
        if (!truth.ok) throw new Error(truth.text);
        setNotice(truth.text);
      }
      todoChanged();
    });
  };
  /** Ein Eintrag – `null` = geklappt, sonst der Satz. */
  const entry = async (data: TimeEntryIn): Promise<string | null> => {
    try {
      show(await api.timeEntry(person, data, view?.month));
      setCap(null);
      // Das Formular ist weg und die Seite kürzer: zurück zum Tag, sonst steht man am Handy im nächsten Abschnitt.
      if (cap) jumpTo(document.getElementById(DAY_HEAD), 'center');
      todoChanged();
      return null;
    } catch (e) {
      return message(e, OFFLINE);
    }
  };
  /** Eine Buchung – `null` = gebucht, sonst die Abweisung, wie sie kam (sie steht am Feld). */
  const book = async (data: TimeEntryIn): Promise<unknown> => {
    try {
      show(await api.timeEntry(person, data, view?.month));
      todoChanged();
      return null;
    } catch (e) {
      return e;
    }
  };
  // ►►► **Der Nachweis ist ein Dokument** – derselbe Entwurf wie überall, das Feld der Absenz
  // als Referenz mit Schloss; die Freigabe trägt ihn ein (`services/fields`). ◄◄◄
  const [proofFor, setProofFor] = useState<TimeAbsence | null>(null);
  const proofArt = proofFor ? view?.vocab.arts.find((a) => a.key === proofFor.art)?.proof ?? 'Nachweis' : '';
  const title = 'Zeit';
  const extra = todo ? <TodoChip items={todo} /> : undefined;
  if (!view) {
    return (
      <Card title={title} anchor="zeiterfassung" jump="Zeit" extra={extra}>
        {loadErr ? <ErrorText msg={loadErr} /> : <Skeleton block={180} lines={3} label="Zeiterfassung wird geladen" />}
      </Card>
    );
  }
  const current = view.contracts.find((c) => c.state === 'current');
  const inView = view.days.find((d) => d.day === sel) ?? null;
  if (inView) held.current = inView;
  const selDay = inView ?? (cap && held.current?.day === cap.day ? held.current : null);
  // Eine Absenz ist, was der Katalog kennt – «Pause» liegt im selben Tag wie Kommen und Gehen.
  const isAbsence = !!cap?.what && view.vocab.arts.some((a) => a.key === cap.what);
  const until = cap && isAbsence ? cap.until || null : null;
  const pick = (d: string) => {
    // Im Werkzeug für eine Absenz setzt ein späterer Tag das «Bis».
    if (cap && isAbsence && d > cap.day) {
      setCap({ ...cap, until: d });
      return;
    }
    setSel(d);
    setCap(null);
  };
  // ►►► **Ohne Vertrag gibt es nichts zu zählen** – ein Satz statt Nullen. Der Vertrag ist die
  // Anstellung und steht EINMAL im Abschnitt «Lohn» (`pay/pay-card`). ◄◄◄
  if (!view.contracts.length) {
    return (
      <Card title={title} anchor="zeiterfassung" jump="Zeit" extra={extra} info={view.vocab.texts.card}>
        <div className="kt-card">
          <span className="kt-card-ic"><Clock aria-hidden /></span>
          <div style={{ flex: 1, minWidth: 0 }}>
            <span className="kt-card-tag">Zeiterfassung</span>
            <div className="kt-card-text">Kein Vertrag
              <small>Stempeln, Stundenkonto und Ferien beginnen mit dem ersten Vertrag – er steht unter «Lohn» bei der Anstellung.</small></div>
          </div>
        </div>
      </Card>
    );
  }
  return (
    <Card title={title} anchor="zeiterfassung" jump="Zeit" extra={extra} info={view.vocab.texts.card}>
      {view.can_stamp && (
        <div style={{ display: 'grid', gap: 4 }}>
          <TimeSwipe present={!!view.present_since} since={view.present_since ?? null}
            lastOut={view.last_out ?? null} ist={view.today_ist} soll={view.today_soll}
            busy={busy} onSwipe={swipe} />
        </div>
      )}
      {/* Unter dem Knopf – und auch ohne ihn (nach dem Austritt), damit kein Fehler still bleibt. */}
      {swipeErr && <ErrorText msg={swipeErr} />}
      {notice && !swipeErr && <Quiet>{notice}</Quiet>}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 160px), 1fr))', gap: '20px 24px' }}>
        <Figure label="Stundenkonto" info={view.vocab.texts.account}
          color={view.account < 0 ? 'var(--danger)' : undefined}>
          {current?.overtime_included && !view.account ? 'Im Lohn enthalten' : `${sgn(view.account)} h`}</Figure>
        <VacationFigure view={view} />
        <Figure label="Vertrag" info={view.vocab.texts.contract}>
          <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}
            style={{ border: 0, background: 'none', padding: 0, font: 'inherit', color: 'var(--accent-ink)',
              cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            {current ? `${hours(current.weekly_minutes)} h${SEP}${daysLabel(current.workdays)}` : 'Kein Vertrag'}
            {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          </button>
        </Figure>
        {!current?.overtime_included && <Overtime view={view} />}
      </div>
      {open && (
        <div style={{ display: 'grid', gap: 12 }}>
          <Quiet>Der Vertrag ist die Anstellung – er steht unter «Lohn» bei der Anstellung.</Quiet>
          <Bookings view={view} onBook={book} />
        </div>
      )}
      {view.has_contract && (
        <>
          <div style={{ height: 1, background: 'var(--border-1)' }} />
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 330px), 1fr))',
            gap: '24px 32px', alignItems: 'start' }}>
            <TimeCalendar month={view.month} days={view.days} vocab={view.vocab} selected={sel}
              range={cap && until ? { from: cap.day, until } : null}
              onPick={pick} onMonth={(step) => { if (!isAbsence) setCap(null); setMonth((m) => shiftMonth(m ?? view.month, step)); }} />
            <div style={{ minWidth: 0 }}>
              {selDay
                ? <TimeDayDetail key={selDay.day} view={view} d={selDay} cap={cap} setCap={setCap} preview={preview}
                    onEntry={entry} onProof={setProofFor} onAssigned={show} />
                : <Quiet>Einen Tag wählen.</Quiet>}
            </div>
          </div>
          <TimeOrders person={person} month={view.month} />
        </>
      )}
      {proofFor && (
        <DraftSheet onCancel={() => setProofFor(null)}
          seed={{ source: 'scan', art: proofArt, hint: `time.proof:${proofFor.id}`,
                  target: { object_id: person, part: `time:${proofFor.id}`, field: 'time.proof', extra: {},
                            label: 'Zeiterfassung', lock: proofArt } }}
          onFiled={() => {
            setProofFor(null);
            todoChanged();
            api.timeView(person, view.month).then(show).catch(tell('Zeiterfassung'));
          }} />
      )}
    </Card>
  );
}
