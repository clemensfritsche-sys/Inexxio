'use client';

/**
 * ►►► **Aussortiert – Spam aus dem Formular der Website** (`services/spam`). ◄◄◄
 *
 * Die KI hat diese Anfragen für Spam gehalten: es gibt keine Person, keine Nachricht, keine
 * Bestätigung. Sie stehen hier, in der Kommunikation der Gesellschaft, die sie bekommen hätte –
 * getrennt vom Verlauf und als Aufgabe («zu tun»), bis jemand entscheidet.
 *
 * **Je Absender eine Karte** (Name + Firma, ohne Firma die E-Mail – ein Bot schickt hunderte):
 * **Spam** gilt für den Absender – alle seine offenen Anfragen, und was danach von ihm kommt, wird
 * still verworfen (im Log). **Kein Spam** gilt je Anfrage und legt sie an wie eben gekommen, samt
 * Bestätigung. Ohne Aussortiertes steht hier nichts.
 */
import { useQuery } from '@tanstack/react-query';
import { Check, ShieldAlert, Trash2 } from 'lucide-react';
import { Card, TodoAt } from '@/components/erp/detail-frame';
import { ErrorText } from '@/components/erp/hints';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { useAction } from '@/lib/use-action';
import { formatWhen, when } from '@/lib/when';
import type { HeldGroup, HeldInquiry } from '@/types';

export function HeldInquiries({ company }: { company: number }) {
  const q = useQuery({
    queryKey: qk.held(company),
    queryFn: ({ signal }) => api.heldInquiries(company, { signal }),
    meta: { what: 'Aussortierte Anfragen' },
  });
  const groups = q.data ?? [];
  if (!groups.length) return null;
  return (
    <TodoAt part="aussortiert" objectId={company}>
      <Card title="Aussortiert" info={'Die KI hält diese Anfragen der Website für Spam: es gibt '
        + 'keine Person, keine Nachricht und keine Bestätigung. Je Absender eine Karte. «Spam» gilt '
        + 'für den Absender – auch für alles, was später von ihm kommt. «Kein Spam» legt eine '
        + 'Anfrage an wie eben gekommen – mit Bestätigung an die Person.'}>
        <div style={{ display: 'grid', gap: 16 }}>
          {groups.map((g, i) => <Group key={g.key} g={g} last={i === groups.length - 1} />)}
        </div>
      </Card>
    </TodoAt>
  );
}

const MUTED = { fontSize: 12, color: 'var(--fg-3)' } as const;

function Group({ g, last }: { g: HeldGroup; last: boolean }) {
  const { busy, error, run } = useAction('Nicht gespeichert');
  const h = g.items[0];
  const many = g.count > 1;
  const facts = [h.firm, many ? null : h.phone, h.source].filter(Boolean).join(' · ');
  return (
    <div style={{ display: 'grid', gap: 6, ...(last ? {} : { paddingBottom: 16, borderBottom: '1px solid var(--border-1)' }) }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}>
        <strong style={{ fontSize: 14, color: 'var(--fg-1)' }}>{h.name}</strong>
        {many
          ? <span style={{ fontSize: 13, color: 'var(--fg-2)' }}>{g.count} Anfragen</span>
          : <span style={{ fontSize: 13, color: 'var(--fg-3)', overflowWrap: 'anywhere' }}>{h.email}</span>}
        <span style={{ flex: 1 }} />
        <span data-tip={formatWhen(h.at)} style={MUTED}>{many ? `zuletzt ${when(h.at)}` : when(h.at)}</span>
      </div>
      {facts && <div style={MUTED}>{facts}</div>}
      <Message h={h} />
      {h.reason && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, ...MUTED }}>
          <ShieldAlert size={13} aria-hidden />{h.reason}
        </div>
      )}
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 4 }}>
        {!many && (
          <button type="button" className="kt-add" disabled={busy}
            data-tip="Die Anfrage anlegen wie eben gekommen – mit Bestätigung an die Person."
            onClick={() => void run(() => api.releaseHeld(h.id))}>
            <Check size={16} aria-hidden />Kein Spam
          </button>
        )}
        <button type="button" className="kt-add" disabled={busy}
          data-tip={many
            ? `Alle ${g.count} Anfragen dieses Absenders sind entschieden – und was später von ihm kommt, wird still verworfen. Alles bleibt im Log.`
            : 'Entschieden – und was später von diesem Absender kommt, wird still verworfen. Alles bleibt im Log.'}
          onClick={() => void run(() => api.discardHeld(h.id))}>
          <Trash2 size={16} aria-hidden />{many ? `Spam (alle ${g.count})` : 'Spam'}
        </button>
      </div>
      {error && <ErrorText msg={error} />}
      {many && <Items items={g.items} />}
    </div>
  );
}

function Message({ h }: { h: HeldInquiry }) {
  return (
    <>
      <p style={{ margin: 0, fontSize: 14, color: 'var(--fg-1)', whiteSpace: 'pre-wrap',
        overflowWrap: 'anywhere' }}>{h.message}</p>
      {h.files.length > 0 && (
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', fontSize: 13 }}>
          {h.files.map((f) => (
            <a key={f.url} href={f.url} target="_blank" rel="noreferrer">{f.name}</a>
          ))}
        </div>
      )}
    </>
  );
}

/** Die einzelnen Anfragen eines Absenders – erst auf Klick; «Kein Spam» gilt je Anfrage. */
function Items({ items }: { items: HeldInquiry[] }) {
  return (
    <details style={{ marginTop: 4 }}>
      <summary style={{ cursor: 'pointer', fontSize: 13, color: 'var(--fg-2)' }}>
        Alle {items.length} Anfragen zeigen
      </summary>
      <div style={{ display: 'grid', gap: 12, marginTop: 10 }}>
        {items.map((h) => <Item key={h.id} h={h} />)}
      </div>
    </details>
  );
}

function Item({ h }: { h: HeldInquiry }) {
  const { busy, error, run } = useAction('Nicht gespeichert');
  return (
    <div style={{ display: 'grid', gap: 4, paddingLeft: 12, borderLeft: '2px solid var(--border-1)' }}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, flexWrap: 'wrap' }}>
        <span style={{ fontSize: 13, color: 'var(--fg-2)', overflowWrap: 'anywhere' }}>{h.email}</span>
        <span style={{ flex: 1 }} />
        <span data-tip={formatWhen(h.at)} style={MUTED}>{when(h.at)}</span>
      </div>
      <Message h={h} />
      <div>
        <button type="button" className="kt-add" disabled={busy}
          data-tip="Nur diese Anfrage anlegen wie eben gekommen – mit Bestätigung an die Person."
          onClick={() => void run(() => api.releaseHeld(h.id))}>
          <Check size={16} aria-hidden />Kein Spam
        </button>
      </div>
      {error && <ErrorText msg={error} />}
    </div>
  );
}
