'use client';

import { FolderOpen, LayoutDashboard, ListTodo, PenLine } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk, useDocumentsOf } from '@/lib/queries';
import { ROLE_CFG, isStaff } from '@/lib/record-status';
import { lookup } from '@/lib/vocab';
import { dayWritten, when } from '@/lib/when';
import { joined } from '@/lib/words';
import type { TimeView, Todo, UserProfile } from '@/types';
import { Card } from '@/components/erp/detail-frame';
import { entriesOf, useHistory } from '@/components/erp/history';
import { InfoHint } from '@/components/erp/hints';
import { Jump } from '@/components/erp/overview-ui';
import { Skeleton } from '@/components/erp/skeleton';
import { daysOf, hm, hours, sgn } from '@/components/erp/time/time-ui';

/** Das Kürzel einer Person – aus ihrem Namen, sonst der Anfang der E-Mail, sonst «?». */
export function userInitials(name: string, email: string | null | undefined): string {
  if (name && name !== email) {
    return name.split(' ').filter(Boolean).map(n => n[0]).join('').toUpperCase().slice(0, 2);
  }
  return email?.[0]?.toUpperCase() ?? '?';
}

/** Wer es ist: das Bild oder das Kürzel gross, daneben zwei Zeilen – in der schwarzen Kachel. */
export function Who({ photoUrl, initials, title, sub }: { photoUrl?: string | null; initials: string; title: string; sub: string }) {
  return (
    <div className="erp-who">
      <span className="erp-av" aria-hidden>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        {photoUrl ? <img src={photoUrl} alt="" /> : initials}
      </span>
      <div><b>{title}</b>{sub && <span className="erp-lab">{sub}</span>}</div>
    </div>
  );
}

/**
 * ►►► **Der Anfang der Seite einer Person** (Kachelseite, Inhaber 23.12.2026). ◄◄◄ Wer es ist, dann zwei Zahlen: beim Personal
 * Stundenkonto und Ferien (nur, wer die Zeit sehen darf), sonst die letzte Nachricht und was zu tun ist. **Nur Auskunft** aus den
 * Abfragen der Abschnitte (Zeit, Verlauf, Dokumente); ein Klick springt dorthin.
 */
export function PersonOverview({ record, initials, seesTime, todo }: {
  record: UserProfile; initials: string; seesTime: boolean; todo: Todo | null | undefined;
}) {
  const id = record.object_id as number;
  const { data: time, error } = useQuery({
    queryKey: qk.time(id), queryFn: ({ signal }) => api.timeView(id, undefined, { signal }),
    enabled: seesTime, meta: { what: 'Zeiterfassung' },
  });
  const documents = useDocumentsOf(id).data?.length ?? 0;
  const counts = !!time?.contracts.length;
  const open = todo?.items ?? [];
  return (
    <Card title="Überblick" icon={LayoutDashboard} jump dark>
      <Who photoUrl={record.photo_url} initials={initials} {...whoIs(record, time)} />
      {seesTime && !time && !error ? <Skeleton lines={2} />
        : counts ? <TimeFigures view={time} /> : <ContactFigures person={id} todo={open.length} />}
      <div className="erp-goes">
        {counts && open.length > 0 && <Jump icon={ListTodo} to={open[0].part} value={String(open.length)} word="zu tun" />}
        <Jump icon={PenLine} to="kommunikation" value="Neu" word="Nachricht oder Notiz" />
        {documents > 0 && <Jump icon={FolderOpen} to="ablage" value={String(documents)} word={documents === 1 ? 'Dokument' : 'Dokumente'} />}
      </div>
    </Card>
  );
}

/** Personal: Funktion (oder Rolle), Gesellschaft, seit wann. Kundschaft: Firma und Ort. */
function whoIs(p: UserProfile, time: TimeView | undefined): { title: string; sub: string } {
  const firm = p.company?.legal_name;
  if (isStaff(p.role)) {
    const c = time?.contracts.find((x) => x.state === 'current');
    return { title: c?.function || (lookup(ROLE_CFG, p.role)?.label ?? p.role),
      sub: joined([firm, c?.service_start ? `seit ${dayWritten(c.service_start)}` : null]) };
  }
  const home = p.addresses?.find((a) => a.is_default_billing) ?? p.addresses?.[0];
  return { title: firm ?? 'Privatperson', sub: home ? joined([[home.zip, home.city].filter(Boolean).join(' '), home.country === 'CH' ? null : home.country]) : 'Noch keine Adresse' };
}

/** Stundenkonto und Ferien – dieselbe Ansicht wie die Zeiterfassung (`qk.time`). */
function TimeFigures({ view }: { view: TimeView }) {
  const now = view.contracts.find((c) => c.state === 'current');
  const y = view.vacation_year;
  // Sind Überstunden im Lohn enthalten, gibt es kein Konto – dann zählt die Woche.
  const flat = now?.overtime_included && !view.account;
  return (
    <div className="erp-duo">
      <div><span className={!flat && view.account < 0 ? 'erp-big is-low' : 'erp-big'}>{flat ? hours(now.weekly_minutes) : sgn(view.account)}</span>
        <span className="erp-lab">{flat ? 'Stunden je Woche, Überstunden im Lohn enthalten' : <>Stundenkonto <InfoHint text={view.vocab.texts.account} /></>}</span></div>
      <div><span className={(y ? y.free : view.vacation) < 0 ? 'erp-big is-low' : 'erp-big'}>{view.day_soll ? daysOf(y ? y.free : view.vacation, view.day_soll) : hm(view.vacation)}</span>
        <span className="erp-lab">{view.day_soll ? 'Tage Ferien frei' : 'Stunden Ferien frei'}</span></div>
    </div>
  );
}

/** Die letzte Nachricht (dieselben Seiten wie der Verlauf darunter) und was zu tun ist. */
function ContactFigures({ person, todo }: { person: number; todo: number }) {
  const { data } = useHistory(person, 'message');
  const last = data && entriesOf(data.pages).find((e) => e.message && !e.message.planned);
  return (
    <div className="erp-duo">
      <div>{!data ? <Skeleton lines={2} /> : <>
        <span className="erp-mid">{last ? when(last.at) : 'Noch keine'}</span>
        <span className="erp-lab">{last ? 'letzte Nachricht' : 'Nachricht'}</span></>}</div>
      <div><span className="erp-big">{todo}</span><span className="erp-lab">zu tun</span></div>
    </div>
  );
}
