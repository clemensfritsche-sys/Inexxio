'use client';

/**
 * ►►► **Zeiterfassung – zwei Kacheln im Personendatensatz.** ◄◄◄
 *
 * `TimeToday` (neben dem Überblick, damit sie am Handy gleich da ist): der Wischknopf (Kommen ↔ Gehen, mit dem Tag als
 * Fortschritt), Ferienanspruch, Vertrag mit den Buchungen, Überzeit. `TimeMonth`: Monat, Tag und Stunden je Auftrag.
 * Stundenkonto und freie Ferien stehen im Überblick (`user-overview`), aus derselben Abfrage. Sichtbar nur im eigenen
 * Datensatz und für den Admin (der Server prüft es, `time_book.may_see`). Jede Handlung antwortet mit der neuen
 * Ansicht – es gibt keinen zweiten Zustand im Browser.
 *
 * **Nur online**: ohne Netz wird nichts gespeichert, ein Satz sagt es.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarDays, ChevronDown, ChevronRight, Clock } from 'lucide-react';
import { Card, TodoChip } from '@/components/erp/detail-frame';
import { ErrorText, InfoHint, Quiet } from '@/components/erp/hints';
import { ApiError, api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { todoChanged } from '@/lib/todo';
import { jumpTo, jumpToPart } from '@/lib/jump';
import { type Direction, SWIPE_WAIT, swipeTruth } from '@/lib/swipe';
import type { TimeAbsence, TimeDay, TimeEntryIn, TimeView, TodoItem } from '@/types';
import { DraftSheet } from '@/components/erp/document-draft';
import { TimeCalendar } from './time-calendar';
import { Bookings } from './time-contracts';
import { type Capture, DAY_HEAD, TimeDayDetail, usePreview } from './time-day';
import { TimeSwipe } from './time-swipe';
import { TimeOrders } from './time-orders';
import { daysLabel, daysOf, hm, hours, sgn, vacationText } from './time-ui';
import { tell } from '@/lib/notice';
import { useAction } from '@/lib/use-action';
import { shownContract } from '@/lib/contract-shown';
import { day as dayText } from '@/lib/when';
import { Skeleton } from '../skeleton';
import { SEP, joined } from '@/lib/words';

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

/** Eine Kennzahl auf Weiss – die Beschriftung, darunter die Zahl. */
function Figure({ label, info, children, color }: {
  label: string; info: string; children: React.ReactNode; color?: string;
}) {
  return (
    <div className="erp-cell"><div>
      <div className="erp-lab" style={{ display: 'flex', alignItems: 'center', gap: 5 }}>{label}<InfoHint text={info} /></div>
      <div className="tabular-nums" style={{ font: '600 18px var(--font-display)', color: color ?? 'var(--fg-1)',
        marginTop: 4, lineHeight: 1.3 }}>{children}</div>
    </div></div>
  );
}

/** **Der Ferienanspruch des Jahres** – woraus das Freie im Überblick kommt: Anspruch samt Übertrag, darunter bezogen,
 *  geplant, gebucht; in Tagen (Tagessoll), die Stunden im Hover. Gerechnet am Server (`TimeView.vacation_year`): am
 *  1. Januar steht der ganze Anspruch da, bei Ein- oder Austritt anteilig. */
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
  const parts = [String(y.year), `${daysOf(y.used, soll)} bezogen`, y.planned ? `${daysOf(y.planned, soll)} geplant` : null,
    y.booked ? `${y.booked > 0 ? '+' : ''}${daysOf(y.booked, soll)} gebucht` : null,
    y.carry ? `${y.carry > 0 ? '+' : ''}${daysOf(y.carry, soll)} aus ${y.year - 1}` : null];
  const tip = `${hm(y.free)} h frei${SEP}Anspruch ${hm(y.entitled)} h${SEP}bezogen ${hm(y.used)} h${SEP}geplant ${hm(y.planned)} h`
    + `${y.carry ? `${SEP}Übertrag ${sgn(y.carry)} h` : ''}. Bei Ein- oder Austritt im Jahr anteilig.`;
  return (
    <Figure label="Ferienanspruch" info={view.vocab.texts.vacation} color={y.free < 0 ? 'var(--danger)' : undefined}>
      <span data-tip={tip}>{daysOf(y.entitled, soll)} Tage</span>
      <Below>{joined(parts)}</Below>
    </Figure>
  );
}

/** Die leise Zeile unter einer Kennzahl. */
function Below({ children }: { children: React.ReactNode }) {
  return <span className="erp-lab" style={{ display: 'block', fontWeight: 400, fontFamily: 'var(--font-body)' }}>{children}</span>;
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
      {hours(now.minutes)} h<Below>höchstens {hours(now.max_minutes)}&nbsp;h</Below>
    </Figure>
  );
}

/** Die Ansicht einer Person – ohne Monat die von heute; die Antwort einer Handlung ist die neue Ansicht (`show`). Der
 *  Monat ist Teil des Schlüssels: eine späte Antwort zeigt keinen alten. */
function useTime(person: number, month?: string) {
  const qc = useQueryClient();
  const { data: view, error } = useQuery({
    queryKey: qk.time(person, month),
    queryFn: ({ signal }) => api.timeView(person, month, { signal }),
    placeholderData: keepPreviousData,
    meta: { what: 'Zeiterfassung' },
  });
  const show = useCallback((v: TimeView) => qc.setQueryData(qk.time(person, month), v), [qc, person, month]);
  return { view, show, failed: error ? message(error, OFFLINE) : null };
}

/** **Kommen und Gehen** – der Wisch, und was danach gilt. */
function useSwipe(person: number, view: TimeView | undefined, show: (v: TimeView) => void) {
  const { busy, error: swipeErr, setError: setSwipeErr, run } = useAction();
  /** Ein Satz ohne Fehler (zweiter Wisch, der nichts geschrieben hat). */
  const [notice, setNotice] = useState<string | null>(null);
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
  return { busy, swipe, error: swipeErr, notice: swipeErr ? null : notice };
}

/** ►► **Die Zeit von heute** ◄◄ – neben dem Überblick. Ohne Vertrag gibt es nichts zu zählen: der Vertrag ist die
 *  Anstellung und steht EINMAL im Abschnitt «Lohn» (`pay/pay-card`). */
export function TimeToday({ person }: { person: number }) {
  const { view, show, failed } = useTime(person);
  const { busy, swipe, error, notice } = useSwipe(person, view, show);
  const [open, setOpen] = useState(false);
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
  if (!view) {
    return (
      <Card title="Zeit" icon={Clock} jump>
        {failed ? <ErrorText msg={failed} /> : <Skeleton block={52} lines={3} label="Zeiterfassung wird geladen" />}
      </Card>
    );
  }
  if (!view.contracts.length) {
    return (
      <Card title="Zeit" icon={Clock} jump dashed>
        <span className="erp-lab" style={{ maxWidth: 300 }}>Noch kein Vertrag. Stempeln, Stundenkonto und Ferien beginnen mit dem ersten.</span>
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => jumpToPart('lohn')}>Zur Anstellung</button>
      </Card>
    );
  }
  // Gilt noch keiner, zählt der nächste geplante – ein erfasster Vertrag ist nicht «Kein Vertrag».
  const contract = shownContract(view.contracts);
  return (
    <Card title="Zeit" icon={Clock} jump anchor="stempeln" info={view.vocab.texts.card}
      right={view.can_stamp ? <span className="erp-lab">{stampState(view)}</span> : undefined}>
      {view.can_stamp && <TimeSwipe present={!!view.present_since} since={view.present_since ?? null}
        lastOut={view.last_out ?? null} ist={view.today_ist} soll={view.today_soll} busy={busy} onSwipe={swipe} />}
      {/* Unter dem Knopf – und auch ohne ihn (nach dem Austritt), damit kein Fehler still bleibt. */}
      {error && <ErrorText msg={error} />}
      {notice && <Quiet>{notice}</Quiet>}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 136px), 1fr))', gap: 8 }}>
        <VacationFigure view={view} />
        <Figure label="Vertrag" info={view.vocab.texts.contract}>
          {contract ? `${hours(contract.weekly_minutes)} h` : 'Kein Vertrag'}
          {contract && <Below>{joined([daysLabel(contract.workdays), contract.state === 'planned' && `ab ${dayText(contract.valid_from)}`])}</Below>}
          <button type="button" className="erp-linkbtn" aria-expanded={open} onClick={() => setOpen(!open)}>
            Buchungen{open ? <ChevronDown size={14} aria-hidden /> : <ChevronRight size={14} aria-hidden />}</button>
        </Figure>
        {!contract?.overtime_included && <Overtime view={view} />}
      </div>
      {open && <Bookings view={view} onBook={book} />}
    </Card>
  );
}

/** «anwesend seit 07:02» – gross genug für das Handy, wo es keinen Hover gibt. */
const stampState = (v: TimeView) => (v.present_since ? `anwesend seit ${v.present_since}`
  : v.last_out ? `gegangen um ${v.last_out}` : 'noch nicht gekommen');

/** ►► **Monat und Tag** ◄◄ – der Kalender, daneben der gewählte Tag mit «Erfassen» und die Stunden je Auftrag. */
export function TimeMonth({ person, todo }: {
  person: number;
  /** Was in der Zeiterfassung zu tun ist – die Zahl neben dem Titel. */
  todo?: TodoItem[];
}) {
  const [month, setMonth] = useState<string | undefined>(undefined);
  const [sel, setSel] = useState<string | null>(null);
  const [cap, setCap] = useState<Capture | null>(null);
  const { view, show } = useTime(person, month);
  const preview = usePreview(person, cap);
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
  // ►►► **Der Nachweis ist ein Dokument** – derselbe Entwurf wie überall, das Feld der Absenz
  // als Referenz mit Schloss; die Freigabe trägt ihn ein (`services/fields`). ◄◄◄
  const [proofFor, setProofFor] = useState<TimeAbsence | null>(null);
  const proofArt = proofFor ? view?.vocab.arts.find((a) => a.key === proofFor.art)?.proof ?? 'Nachweis' : '';
  // Laden, Fehler und «kein Vertrag» sagt die Kachel oben (`TimeToday`).
  if (!view?.has_contract) return null;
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
  return (
    <Card title="Kalender" icon={CalendarDays} anchor="zeiterfassung" jump wide extra={todo ? <TodoChip items={todo} /> : undefined}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 330px), 1fr))',
        gap: '24px 32px', alignItems: 'start' }}>
        <TimeCalendar month={view.month} days={view.days} vocab={view.vocab} selected={sel}
          range={cap && until ? { from: cap.day, until } : null}
          onPick={pick} onMonth={(step) => { if (!isAbsence) setCap(null); setMonth((m) => shiftMonth(m ?? view.month, step)); }} />
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 24 }}>
          {selDay
            ? <TimeDayDetail key={selDay.day} view={view} d={selDay} cap={cap} setCap={setCap} preview={preview}
                onEntry={entry} onProof={setProofFor} onAssigned={show} />
            : <Quiet>Einen Tag wählen.</Quiet>}
          <TimeOrders person={person} month={view.month} />
        </div>
      </div>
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
