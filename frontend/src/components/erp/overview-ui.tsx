'use client';

import { useState } from 'react';
import { ArrowLeftRight, ArrowRight, ArrowUpRight, Banknote, BookOpen, CalendarDays, Clock, Coins, FileText, Landmark, ListTodo, Mail, Megaphone, Receipt, Scale, ShieldQuestion, Sparkles, Truck, type LucideIcon } from 'lucide-react';
import { jumpToPart } from '@/lib/jump';
import { placesOf, todoKind } from '@/lib/todo';
import type { TodoItem } from '@/types';
import { TileIcon } from '@/components/erp/detail-frame';

/**
 * ►►► **Der Anfang einer Kachelseite – was jeder Datensatz teilt** (Inhaber 23.12.2026). ◄◄◄
 * Der Pfeil zum Abschnitt (`Go`), die Zahl, die zu ihrer Stelle springt (`Jump`, in der schwarzen Kachel) und «Zu tun» als
 * Kacheln (`TodoTiles`). Alles nur Auskunft: ein Klick springt, gehandelt wird an der Stelle.
 */

/** Zum Abschnitt – ein Pfeil rechts im Kopf der Kachel. */
export function Go({ to, name }: { to: string; name: string }) {
  return <button type="button" className="erp-open" aria-label={`Zum Abschnitt ${name}`} data-tip={`Zum Abschnitt ${name}`}
    onClick={() => jumpToPart(to)}><ArrowUpRight size={20} aria-hidden /></button>;
}

/** Eine Zahl, die zu ihrer Stelle springt. */
export function Jump({ to, value, word, icon: Icon }: { to: string; value: string; word: string; icon: LucideIcon }) {
  return (
    <button type="button" className="erp-go" onClick={() => jumpToPart(to)}>
      <Icon size={18} strokeWidth={1.75} aria-hidden /><span className="erp-mid">{value}</span><span className="erp-lab">{word}</span>
    </button>
  );
}

/** Das Symbol je Art – nach dem Anfang des Schlüssels, der genauere zuerst; sonst die Liste. */
const ICONS: [string, LucideIcon][] = [
  ['money-import', Truck], ['money-rate', ArrowLeftRight], ['money-', Receipt], ['bank-', Landmark], ['vat-', Coins], ['books-', BookOpen],
  ['pay-', Banknote], ['time', Clock], ['holidays', CalendarDays], ['deadline', CalendarDays], ['legal', Scale], ['msg', Mail], ['unfiled', FileText],
  ['recall', Megaphone], ['ai-cap', Sparkles], ['proposal', Sparkles], ['held', ShieldQuestion],
];
const iconOf = (i: TodoItem) => ICONS.find(([kind]) => i.key.startsWith(kind))?.[1] ?? ListTodo;
const wordOf = (items: TodoItem[]) => (items.length === 1 ? items[0].what : `${items.length} ${items[0].what_many}`);

/** So viele Kacheln auf einmal – der Rest auf einen Klick. */
const SHOWN = 8;

/** ►► **«Zu tun»** – je Sache eine Kachel, in der Reihenfolge des Servers (heute nötig zuerst); die erste trägt den einen
 *  roten Knopf (`calm`: den trägt schon der Kopf). Wie sie heisst, sagt der Server (`what`). Ohne Aufgabe steht nichts da. ◄◄ */
export function TodoTiles({ items, calm }: { items: TodoItem[]; calm?: boolean }) {
  const [more, setMore] = useState(false);
  const byKind = new Map<string, TodoItem[]>();
  // Ein Vorschlag steht als Karte schon zuoberst (`pinned`) – eine Kachel, die nur dorthin führt, wäre er zweimal.
  for (const i of items.filter((x) => x.part !== 'handgriffe')) { const k = `${todoKind(i)}:${i.part}`; byKind.set(k, [...(byKind.get(k) ?? []), i]); }
  const groups = [...byKind.values()];
  if (!groups.length) return null;
  return (
    <section aria-label="Zu tun" className="erp-todos">
      {(more ? groups : groups.slice(0, SHOWN)).map((g, n) => (
          <div key={g[0].key} className={n === 0 && !calm ? 'erp-todo is-first' : n === (calm ? 0 : 1) ? 'erp-todo is-second' : 'erp-todo'}>
            <div className="erp-todo-h">
              <TileIcon icon={iconOf(g[0])} />
              <span className="erp-chip">{g[0].why}</span>
            </div>
            <b>{wordOf(g)}</b>
            {g[0].orphan && !g[0].mine && <span className="erp-lab">Niemand im Personal kann das</span>}
            {/* Das Budget der KI hat keine Stelle auf der Seite – ein Knopf täte nichts. */}
            {g[0].part !== 'ki' && <button type="button" aria-label={`${wordOf(g)}: zur Stelle`} onClick={() => jumpToPart(...placesOf(g[0]))}>
              Öffnen<ArrowRight size={17} aria-hidden /></button>}
          </div>
      ))}
      {!more && groups.length > SHOWN && (
        <button type="button" className="erp-actbtn erp-actbtn-neutral" onClick={() => setMore(true)}>Alle {groups.length} zeigen</button>)}
    </section>
  );
}
