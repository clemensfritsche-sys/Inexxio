'use client';

/**
 * ►►► **Die Kündigung – was sie bewirkt, bevor sie gespeichert ist** (Lohn-Durchlauf 3). ◄◄◄
 *
 * Die Kündigung ist eine gewöhnliche Personalangabe (`notice`, nur der Admin); ihre Felder kommen
 * aus dem Schema wie jede andere (`staff-facts.FactForm`). Hier steht nur, was die Kündigung
 * dazu braucht: **welche Felder** zur Art passen (`noticeShows` – fristlos und Form nur bei einer
 * Kündigung, «Sperrgründe geprüft» nur, wenn die Firma ordentlich kündigt, «Abzug bestätigt» nur,
 * wo er erlaubt ist) und die **Vorschau** vom Server (`POST …/staff-facts/notice/preview`,
 * `leaving.preview`): der Austrittstag A Schritt für Schritt mit Rechtsgrundlage, die Hinweise,
 * nichtig mit dem ersten Tag, an dem neu gekündigt werden kann. Gerechnet wird nichts hier.
 */
import { CalendarX2, CircleAlert } from 'lucide-react';
import { ErrorText, Quiet } from '@/components/erp/hints';
import { Skeleton } from '@/components/erp/skeleton';
import { api } from '@/lib/api';
import { useDebouncedQuery } from '@/lib/queries';
import { day } from '@/lib/when';
import { rejection } from './pay-ui';

type Value = Record<string, unknown>;
/** Wer kündigen kann (`notice.by`) – die Person selbst oder die Firma; die übrigen Arten sind kein Kündigen. */
const [PERSON, FIRM] = ['employee', 'company'];
const NOTICE = [PERSON, FIRM];

/** **Gehört dieses Feld zu dieser Kündigung?** – dieselben Grenzen, die der Server prüft
 *  (`domain/staff_facts`, Beschreibungen im Schema); ein Feld ausserhalb wird nicht angeboten. */
export function noticeShows(key: string, v: Value, probation = false): boolean {
  const by = String(v.by ?? '');
  const immediate = v.immediate === true;
  if (key === 'immediate' || key === 'form') return NOTICE.includes(by);
  if (key === 'bans_checked') return by === FIRM && !immediate && !probation;
  if (key === 'deduct_ok') return by === PERSON || (by === FIRM && immediate);
  return true;
}

/** Was eine Kündigung an Werten sendet – nur die Felder, die zu ihr gehören. */
export function noticeValue(v: Value, probation = false): Value {
  return Object.fromEntries(Object.entries(v).filter(([k]) => noticeShows(k, v, probation)));
}

type Preview = Awaited<ReturnType<typeof api.noticePreview>>;

/** **Die Vorschau** – `null`, solange Art oder Zugang fehlen. Die Abweisung des Servers (am Feld)
 *  gibt sie an das Formular weiter (`onFields`). */
export function useNoticePreview(person: number, value: Value, from: string) {
  const ready = !!value.by && !!from;
  return useDebouncedQuery({
    name: 'notice',
    input: ready ? { person, value, valid_from: from } : null,
    ask: (i, req) => api.noticePreview(i.person, { value: i.value, valid_from: i.valid_from }, req),
    what: 'Vorschau der Kündigung',
  });
}

function Steps({ p }: { p: Preview }) {
  return (
    <ol style={{ display: 'grid', gap: 6, margin: 0, padding: 0, listStyle: 'none' }}>
      {(p.steps ?? []).map((s, i) => (
        <li key={i} style={{ display: 'grid', gridTemplateColumns: '88px minmax(0, 1fr)', gap: 10, fontSize: 13 }}>
          <span className="ix-tnum" style={{ color: s.day ? 'var(--fg-1)' : 'var(--fg-4)' }}>{day(s.day)}</span>
          <span style={{ color: 'var(--fg-2)', minWidth: 0 }}>
            {s.text}
            {s.source && <span style={{ color: 'var(--fg-4)' }}> · {s.source}</span>}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** **Was diese Kündigung bewirkt** – der Austrittstag gross, darunter die Schritte und Hinweise. */
export function NoticePreview({ preview, loading, error }: {
  preview: Preview | undefined; loading: boolean; error: unknown;
}) {
  if (error && !preview) {
    const r = rejection(error, 'Keine Verbindung – Vorschau nicht geladen.');
    return r.msg ? <ErrorText msg={r.msg} /> : null;   // am Feld steht es schon
  }
  if (!preview) return loading ? <Skeleton lines={3} label="Vorschau wird gerechnet" /> : null;
  const p = preview;
  return (
    <div data-where-kind="staff.notice.preview" style={{ display: 'grid', gap: 10, padding: '12px 14px',
      borderRadius: 8, background: 'var(--bg-2)', opacity: loading ? 0.6 : 1 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, flexWrap: 'wrap' }}>
        <CalendarX2 size={15} aria-hidden style={{ color: p.day ? 'var(--fg-2)' : 'var(--danger)', alignSelf: 'center' }} />
        {p.day
          ? <span style={{ fontSize: 15, fontWeight: 600, color: 'var(--fg-1)' }}>
              Austritt am <span className="ix-tnum">{day(p.day)}</span></span>
          : <span style={{ fontSize: 15, fontWeight: 600, color: 'var(--danger)' }}>
              Nichtig{p.earliest ? <> – frühestens ab <span className="ix-tnum">{day(p.earliest)}</span></> : null}</span>}
        {p.probation && <span style={{ fontSize: 12.5, color: 'var(--fg-3)' }}>in der Probezeit</span>}
        {p.too_early && <span style={{ fontSize: 12.5, color: 'var(--fg-3)' }}
          data-tip="Der genannte Termin war zu früh – die Kündigung gilt auf den nächsten zulässigen Tag.">Termin zu früh</span>}
      </div>
      {p.void && <Quiet>{p.void}</Quiet>}
      <Steps p={p} />
      {(p.hints ?? []).map((h) => (
        <div key={h} style={{ display: 'flex', gap: 8, fontSize: 12.5, color: 'var(--fg-3)' }}>
          <CircleAlert size={13} aria-hidden style={{ flex: 'none', marginTop: 2, color: 'var(--warning)' }} />
          <span style={{ minWidth: 0 }}>{h}</span>
        </div>
      ))}
      {p.problem && !p.field && <ErrorText msg={p.problem} />}
    </div>
  );
}
