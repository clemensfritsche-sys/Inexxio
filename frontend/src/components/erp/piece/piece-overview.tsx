'use client';

import type { ReactNode } from 'react';
import { CalendarClock, Combine, LayoutDashboard, Ruler, ShieldCheck } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { qk } from '@/lib/queries';
import { formatQuantityNumber } from '@/lib/utils';
import { day } from '@/lib/when';
import { SEP, WORDS } from '@/lib/words';
import type { Piece } from '@/types';
import { Card } from '@/components/erp/detail-frame';
import { IdentText } from '@/components/erp/ident-text';
import { ObjId } from '@/components/erp/obj-id';
import { Jump } from '@/components/erp/overview-ui';
import { pieceStatus } from '@/lib/record-status';

const qty = (v: string | number) => formatQuantityNumber(Number(v), 3);
/** So viele Sprünge haben nebeneinander Platz. */
const GOES = 3;

/** Die Mappe eines Stücks – dieselbe Abfrage wie ihr Abschnitt. */
export function useConformity(piece: number) {
  return useQuery({
    queryKey: qk.conformity(piece), queryFn: ({ signal }) => api.pieceConformity(piece, { signal }), meta: { what: 'Konformität' },
  });
}

/**
 * ►►► **Der Anfang der Seite eines Stücks – die schwarze Kachel** (Kachelseite). ◄◄◄ Zuerst sein Zustand in einem Wort und
 * warum, dann wo es liegt und in welchem Auftrag es ist; darunter Mappe, Frist, Verbautes und ein Rest. **Nur Auskunft** aus den Abfragen der
 * Abschnitte, ein Klick springt dorthin. Gesperrt ist gelb: Rot wäre auf Schwarz nicht lesbar.
 */
export function PieceOverview({ piece }: { piece: Piece }) {
  const word = pieceStatus(piece.state)?.label ?? piece.state;
  const place = piece.chain[0];
  return (
    <Card title="Überblick" icon={LayoutDashboard} jump dark>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
        <span className={piece.state === 'blocked' ? 'erp-big is-low' : 'erp-big'} style={{ whiteSpace: 'normal', hyphens: 'auto' }}>
          {word.charAt(0).toUpperCase() + word.slice(1)}</span>
        {piece.mark_reason && <span className="erp-lab" style={{ overflowWrap: 'anywhere' }}>{piece.mark_reason}</span>}
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: 14, color: 'var(--fg-2)' }}>
        {piece.state !== 'scrapped' && piece.state !== 'void' && place && <Line word="Ort"><ObjId value={place.object_id} /> <IdentText text={place.name} /></Line>}
        {piece.order && <Line word="Auftrag"><ObjId value={piece.order.object_id} /> {piece.order.name}</Line>}
        {piece.rented && <Line word="Mietvertrag"><ObjId value={piece.rented.object_id} /> {piece.rented.name}</Line>}
        <Line word={WORDS.version}>{piece.version_nr.split('-').pop()}{piece.version_locked && `${SEP}gesperrt`}</Line>
        <Line word="Inhalt">{qty(piece.content)} {piece.unit}</Line>
        {piece.warranty_until && <Line word="Garantie bis">{day(piece.warranty_until)}</Line>}
      </div>
      <div className="erp-goes is-end"><Goes piece={piece} /></div>
    </Card>
  );
}

function Line({ word, children }: { word: string; children: ReactNode }) {
  return <span style={{ overflowWrap: 'anywhere' }}><span style={{ color: 'var(--fg-3)' }}>{word}</span>{' '}
    <span style={{ color: 'var(--fg-1)', fontWeight: 600 }}>{children}</span></span>;
}

/** Rest, nächste Frist, Mappe, Verbautes – nur, was es an diesem Stück gibt, das Wichtigere zuerst. */
function Goes({ piece }: { piece: Piece }) {
  const id = piece.object_id;
  const c = useConformity(id).data;
  const deadlines = useQuery({
    queryKey: qk.deadlines(id), queryFn: ({ signal }) => api.deadlines(id, { signal }), meta: { what: 'Fristen' },
  }).data ?? [];
  const next = deadlines.filter((d) => ['later', 'due', 'over', 'running'].includes(d.state)).sort((a, b) => a.until.localeCompare(b.until))[0];
  const parts = piece.contains.length;
  const used = Number(piece.rest) !== Number(piece.content);
  // «Vollständig», nie «in Ordnung»: ob die Unterlagen stimmen, prüft der Mensch.
  const folder = c?.case && (c.points.length > 0 || c.missing > 0) ? c : null;
  return (
    <>
      {[
        used && <Jump key="rest" icon={Ruler} to="stueck" value={qty(piece.rest)} word={`${piece.unit} Rest von ${qty(piece.content)}`} />,
        next && <Jump key="frist" icon={CalendarClock} to="fristen" value={day(next.until)} word={next.art} />,
        folder && <Jump key="mappe" icon={ShieldCheck} to="konformitaet" value={folder.missing ? String(folder.missing) : 'Vollständig'}
          word={folder.missing === 1 ? 'Punkt fehlt in der Mappe' : folder.missing ? 'Punkte fehlen in der Mappe' : 'Mappe'} />,
        parts > 0 && <Jump key="teile" icon={Combine} to="verbaut" value={String(parts)} word={parts === 1 ? 'Teil enthalten' : 'Teile enthalten'} />,
      ].filter(Boolean).slice(0, GOES)}
    </>
  );
}
