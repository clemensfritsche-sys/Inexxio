'use client';

import { Ban, CheckCircle2, Clock } from 'lucide-react';
import { api } from '@/lib/api';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { PIECE_WORDS, lookup } from '@/lib/vocab';
import { SEP } from '@/lib/words';
import { formatWhen } from '@/lib/when';
import { StatusBadge } from '@/components/erp/fields';
import { IdentText } from '@/components/erp/ident-text';
import { ObjId } from '@/components/erp/obj-id';
import { Amount } from '@/components/erp/ui/ledger';
import type { PieceHit, PieceRow } from '@/types';

/**
 * ►►► **Der Zustand eines Stücks** als Etikett mit Wort (abgeleitet am Server, R14): nur «frei bei uns» zählt zum
 * Bestand; gesperrt ist rot, im Auftrag wartet, alles andere ist nicht da. ◄◄◄
 */
const STATE_CFG: Record<keyof typeof PIECE_WORDS.state, StatusCfg> = {
  free: { label: PIECE_WORDS.state.free, ...TONE.done, icon: CheckCircle2 },
  blocked: { label: PIECE_WORDS.state.blocked, ...TONE.danger, icon: Ban },
  in_order: { label: PIECE_WORDS.state.in_order, ...TONE.pending, icon: Clock },
  scrapped: { label: PIECE_WORDS.state.scrapped, ...TONE.closed },
  used: { label: PIECE_WORDS.state.used, ...TONE.closed },
  built_in: { label: PIECE_WORDS.state.built_in, ...TONE.closed },
  person: { label: PIECE_WORDS.state.person, ...TONE.closed },
  customer: { label: PIECE_WORDS.state.customer, ...TONE.closed },
  rented: { label: PIECE_WORDS.state.rented, ...TONE.pending, icon: Clock },
  elsewhere: { label: PIECE_WORDS.state.elsewhere, ...TONE.closed },
};

export function pieceStatus(state: string): StatusCfg | undefined {
  return lookup(STATE_CFG, state);
}

/**
 * **Wo ein Stück hin darf** – zuerst Lagerplätze (Stücke eines Betriebsmittels, aus der Suche der Stücke), dann Personen
 * und Firmen aus der Referenzsuche. Ein Stück, das kein Lagerplatz ist, darf auch Halter sein (eingebaut).
 */
export function findHolder(q: string) {
  return Promise.all([api.searchPieces(q, 'place'), api.documentTargets(q)]).then(([places, rows]) => [
    ...places.map((h) => ({ object_id: h.object_id, name: h.name })),
    ...rows.filter((r) => r.type === 'user' || r.type === 'organization')
      .map((r) => ({ object_id: r.object_id, name: r.label })),
  ]);
}

/**
 * **Ein Stück finden** – über seine Nummer oder Bezeichnung, Nummer oder Name seines Artikels (gescannt oder getippt). Die freien
 * zuerst; wer nicht frei ist, trägt seinen Zustand im Namen («… | gesperrt», B16) – man sieht es vor dem Klick.
 */
export function findPiece(q: string) {
  return api.searchPieces(q, 'grip').then((rows) => rows.map((h: PieceHit) => {
    const word = h.state === 'free' ? undefined : lookup(PIECE_WORDS.state, h.state);
    return { object_id: h.object_id, name: word ? `${h.name}${SEP}${word}` : h.name };
  }));
}

/** **Eine Person oder Firma** – Lieferant oder Kunde. */
export function findParty(q: string) {
  return api.documentTargets(q).then((rows) => rows
    .filter((r) => r.type === 'user' || r.type === 'organization')
    .map((r) => ({ object_id: r.object_id, name: r.label })));
}

/**
 * **Ein Stück in einer Liste**: Nummer, Bezeichnung, Fassung, Zustand, Inhalt, Los, Ort, Einstand – ein Klick auf die Nummer öffnet
 * es. `actions` steht am Ende (Auftrag: «Loslassen»).
 */
export function PieceLine({ p, actions, quietCost = false }: {
  p: PieceRow; actions?: React.ReactNode;
  /** Im Auftrag zählt die Arbeit: ohne Einstand steht dort nichts statt «—» (was fehlt, sagen die Kosten). */
  quietCost?: boolean;
}) {
  const cfg = pieceStatus(p.state);
  const w = formatWhen(p.created_at);
  const amount = Number(p.rest) === Number(p.content) ? `${Number(p.content)} ${p.unit}`
    : `Rest ${Number(p.rest)} von ${Number(p.content)} ${p.unit}`;
  const extra = [p.designation, p.version_nr, p.origin === 'customer' ? PIECE_WORDS.origin.customer : null, amount, p.lot ? `Los ${p.lot}` : null,
    p.holder ? p.holder.name : null].filter(Boolean).join(SEP);
  return (
    <div className="ix-row" style={{ display: 'flex', alignItems: 'baseline', gap: 12, minWidth: 0, padding: '8px 0',
      borderBottom: '1px solid var(--border-1)', flexWrap: 'wrap' }}>
      <ObjId value={p.object_id} />
      {cfg && <StatusBadge cfg={cfg} />}
      <span style={{ flex: '1 1 200px', minWidth: 0, fontSize: 12.5, color: 'var(--fg-3)', overflowWrap: 'anywhere' }}><IdentText text={extra} /></span>
      {actions}
      <span className="ix-tnum" style={{ flex: 'none', fontSize: 12, color: 'var(--fg-3)' }} data-tip={w.title}>{w.text}</span>
      {(p.cost != null || !quietCost) && (
        <span style={{ flex: 'none' }} data-tip={p.cost == null ? 'Ohne Belegzeile – kein Einstand.' : 'Einstand je Stück in Franken.'}>
          <Amount value={p.cost ?? null} currency={p.cost == null ? undefined : 'CHF'} color="var(--fg-2)" />
        </span>
      )}
    </div>
  );
}
