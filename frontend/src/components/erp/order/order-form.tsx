'use client';

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { Proposal } from '@/lib/proposal';

/**
 * ►►► **Ein Formular zugleich im Abschnitt «Geld»** (E5 Runde 2, C2). ◄◄◄ Welches offen ist, steht an
 * EINER Stelle: der Schlüssel der Handlung (`pay`, `offer`, `credit:<Rechnung>`, `reverse:<Ereignis>` …)
 * und wo es steht – unter «Als Nächstes» (`bar`) oder in seiner Zeile (`row`). Öffnet man ein zweites,
 * schliesst das erste; jedes Formular hat «Zurück». Positionen (`line:…`) sind Editoren mit Auto-Save,
 * kein Formular mit Knopf – sie lassen den schwarzen Knopf von «Als Nächstes» stehen.
 */
export type FormAt = 'bar' | 'row';
export interface OpenForm { key: string; at: FormAt }

/** **Ein Formular aus einem Vorschlag** – öffnet ausgefüllt; ist es gestellt, ist der Vorschlag erledigt. */
export interface ProposedForm { order: number; key: string; handgriff: number; proposal: Proposal }

interface FormState {
  /** Der Vorschlag, der das offene Formular ausfüllt – sonst `null`. */
  given: ProposedForm | null;
  open: OpenForm | null;
  show: (key: string, at: FormAt) => void;
  close: () => void;
  /** Ist genau dieses Formular an dieser Stelle offen? */
  is: (key: string, at: FormAt) => boolean;
}

const MoneyForm = createContext<FormState>({ given: null, open: null, show: () => {}, close: () => {}, is: () => false });

/** Das Ereignis, mit dem der Hauptknopf im Kopf ein Formular in «Als Nächstes» öffnet. */
const OPEN_EVENT = 'ix:money-form';

/** **Der Hauptknopf im Kopf öffnet sein Formular** (er springt dazu in den Abschnitt). */
export function openMoneyForm(key: string): void {
  window.dispatchEvent(new CustomEvent(OPEN_EVENT, { detail: key }));
}

/** Wartet, bis der Auftrag dasteht – der Klick kommt oft von einem anderen Datensatz. */
let proposed: ProposedForm | null = null;
const PROPOSED_EVENT = 'ix:money-proposed';

export function proposeMoneyForm(p: ProposedForm): void {
  proposed = p;
  window.dispatchEvent(new Event(PROPOSED_EVENT));
}

/** Hält das offene Formular – um den Abschnitt «Geld» herum. */
export function MoneyFormHost({ order, children }: { order: number; children: ReactNode }) {
  const [open, setOpen] = useState<OpenForm | null>(null);
  const [given, setGiven] = useState<ProposedForm | null>(null);
  useEffect(() => {
    const take = () => {
      if (proposed?.order !== order) return;
      setGiven(proposed);
      setOpen({ key: proposed.key, at: 'bar' });
      proposed = null;
    };
    take();
    window.addEventListener(PROPOSED_EVENT, take);
    return () => window.removeEventListener(PROPOSED_EVENT, take);
  }, [order]);
  useEffect(() => {
    const on = (e: Event) => { setGiven(null); setOpen({ key: String((e as CustomEvent).detail), at: 'bar' }); };
    window.addEventListener(OPEN_EVENT, on);
    return () => window.removeEventListener(OPEN_EVENT, on);
  }, []);
  const value = useMemo<FormState>(() => ({
    open, given,
    show: (key, at) => { setGiven(null); setOpen((now) => (now?.key === key && now.at === at ? null : { key, at })); },
    close: () => { setGiven(null); setOpen(null); },
    is: (key, at) => open?.key === key && open.at === at,
  }), [open, given]);
  return <MoneyForm.Provider value={value}>{children}</MoneyForm.Provider>;
}

export function useMoneyForm(): FormState {
  return useContext(MoneyForm);
}

/** Ein Formular mit eigenem schwarzen Knopf ist offen – dann tritt «Als Nächstes» zurück. */
export function formWithButton(open: OpenForm | null): boolean {
  return open != null && !open.key.startsWith('line:');
}
