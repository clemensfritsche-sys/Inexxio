'use client';

import { LockKeyhole } from 'lucide-react';
import { People } from '@/components/erp/communication/people';
import type { Person } from '@/components/erp/communication/shared';

// ►►► **Das Schloss** (`services/viewers`) – an einem Dokument oder einer Nachricht: nur die
// gewählten Personen sehen es, dazu immer der Admin – im ERP nur Personal, nach aussen öffnet der
// Link es nur, wer angemeldet darin steht (auch Kunden, Senden U20); die KI sieht, was ihre Person
// sieht (arbeitet sie für niemanden, sieht sie es nicht). `null` = offen. Drei Bausteine, überall
// dieselben: der Knopf, die Personen, das Zeichen. ◄◄◄

/** Was das Schloss tut – ein Satz für Knopf und Zeichen. */
export const LOCK_TIP = 'Vertraulich – nur diese Personen sehen es, dazu der Admin; die KI nur, wenn sie für eine von ihnen arbeitet';

/** Der Knopf: abschliessen (zuerst nur ich) ↔ öffnen. */
export function LockButton({ value, onChange, me, size = 36 }: {
  value: Person[] | null; onChange: (v: Person[] | null) => void; me: Person | null; size?: number;
}) {
  const on = value !== null;
  return (
    <button type="button" aria-pressed={on} aria-label="Vertraulich"
      data-tip={on ? 'Wieder für alle öffnen' : 'Vertraulich – nur bestimmte Personen sehen es'}
      onClick={() => onChange(on ? null : me ? [me] : [])}
      style={{ width: size, height: size, borderRadius: 'var(--r)', border: 0, cursor: 'pointer', flex: 'none',
        display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
        background: on ? 'var(--fg-1)' : 'transparent', color: on ? 'var(--bg-1)' : 'var(--fg-3)' }}>
      <LockKeyhole size={16} />
    </button>
  );
}

/** **Wer es anlegt, steht immer im Schloss** – so sagt es der Server (`[]` = nur ich), so zeigt es
 *  der Entwurf: ein zugesperrtes Schloss ohne mich (aus einem Vorschlag) bekommt mich als ersten
 *  Namen. Offen bleibt offen. */
export function withCreator(value: Person[] | null, me: Person | null): Person[] | null {
  if (value === null || me === null || value.some((p) => p.object_id === me.object_id)) return value;
  return [me, ...value];
}

/** Wer es sehen darf – jede Person, auch von aussen; wer es angelegt hat, bleibt darin. */
export function LockPeople({ value, onChange, creator }: {
  value: Person[]; onChange: (v: Person[]) => void;
  /** Wer es angelegt hat – lässt sich nicht entfernen. */
  creator: number | null;
}) {
  return (
    <People value={value} onChange={onChange} placeholder="Personen hinzufügen"
      more="Weitere hinzufügen – Name tippen"
      locked={new Set(creator != null ? [creator] : [])}
      lockedTip="Wer es angelegt hat, sieht es immer" />
  );
}

/** ►► **«Für alle öffnen»** – das Schloss wegnehmen, als Wort: danach steht es überall (Verlauf, Suche, KI). ◄◄ */
export function OpenForAll({ onOpen, busy }: { onOpen: () => void; busy?: boolean }) {
  return <button type="button" className="erp-linkbtn" disabled={busy} onClick={onOpen}>Für alle öffnen</button>;
}

/** Das Zeichen an einem Dokument – im Hover, wer es sieht; eine Nachricht trägt Zeichen und Wort (`communication/sign`). */
export function LockMark({ viewers, size = 13 }: { viewers?: { name?: string | null }[] | null; size?: number }) {
  const names = (viewers ?? []).map((v) => v.name).filter(Boolean).join(', ');
  return (
    <span data-tip={names ? `Vertraulich – sehen: ${names} (und der Admin)` : LOCK_TIP}
      aria-label="Vertraulich" style={{ display: 'inline-flex', color: 'var(--fg-3)', flex: 'none' }}>
      <LockKeyhole size={size} />
    </span>
  );
}
