/**
 * ►►► **Aufgaben – das rote Zeichen** (Backend `services/tasks`, Projektakte
 * `docs/konzept/aufgaben.md`). ◄◄◄
 *
 * Der Server sagt, was ich sehe: meine Aufgabe, jede, die ich nehmen kann (frei, ich darf und
 * kann sie), beim Admin jede, bei allen die verwaisten («!»). Hier steht nur, wie es sich zeigt:
 * das rote Zeichen am Symbol (Feed und Kopf), an der Stelle (`data-todo` = `part`) und der
 * Sprung dorthin. Was zu tun ist, sagt der Server in einem Wort (`what`, `domain/task_words`).
 */
import { createContext, useContext } from 'react';
import type { Todo, TodoItem } from '@/types';
import { jumpToPart } from '@/lib/jump';
import { joined } from '@/lib/words';

/** Etwas, das die Aufgaben ändern kann, ist geschehen – der Feed lädt sie neu. */
export const TODO_CHANGED = 'erp:todo-changed';

export function todoChanged(): void {
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(TODO_CHANGED));
}

/** Die Zeichen je Datensatz – gehalten von der Feed-Seite, gelesen an der Stelle (Schritt). */
export const TodoContext = createContext<Map<number, Todo>>(new Map());

/** Die Aufgaben an einer Stelle – mit Datensatz (ein Abschnitt wie «wiederholung») oder ohne
 *  (`step:<id>` ist im ganzen ERP eindeutig). */
export function useTodoAt(part: string, objectId?: number | null): TodoItem[] {
  const all = useContext(TodoContext);
  const rows = objectId != null ? [all.get(objectId)].filter((r): r is Todo => !!r) : [...all.values()];
  return rows.flatMap((r) => r.items.filter((i) => i.part === part));
}

export function sectionItems(todo: Todo | null | undefined, ...sections: string[]): TodoItem[] {
  return (todo?.items ?? []).filter((i) => sections.includes(i.part));
}

/** Der Hover: «Zu tun» mit dem Grund für den Platz («Fertig bis morgen») – oder, wenn niemand im Personal es kann (Recht und Kompetenz), das. Der
 *  Admin sieht dazu, wer sie genommen hat (`holder_names` kommt nur zu ihm). */
export function todoTip(items: TodoItem[]): string {
  if (items.length && items.every((i) => i.orphan && !i.mine)) return 'Niemand im Personal kann das';
  const who = [...new Set(items.flatMap((i) => i.holder_names))];
  // Die erste ist die dringendste (`domain/task_order` am Server) – ihr Satz sagt, warum sie dort steht.
  return joined(['Zu tun', who.length ? `genommen von ${who.join(', ')}` : items[0]?.why]);
}

/** Dieselbe Sache: gleiche Art und gleiches Wort – «Gehen» nachtragen ist nicht Zeit nachtragen. */
export const todoKind = (i: TodoItem) => `${i.key.split(':')[0]}:${i.what_many}`;

/** Was an einem Datensatz zu tun ist – die erste Sache (die dringendste), gezählt («3 Rechnungen bezahlen»), dazu wie viele andere. */
export function todoWord(items: TodoItem[]): string {
  const first = items[0];
  const same = items.filter((i) => todoKind(i) === todoKind(first)).length;
  const others = items.length - same;
  return joined([same > 1 ? `${same} ${first.what_many}` : first.what, others ? `+${others}` : null]);
}

/** Die eine Personalangabe, die eine Aufgabe meint (`staff.<Art>`) – sonst gilt ihr Abschnitt. */
export const factOf = (i: TodoItem): string | null =>
  i.key.startsWith('pay-pk-in:') ? 'staff.bvg' : i.key.match(/^(?:field|pay-admin):\d+:(staff\.\w+)$/)?.[1] ?? null;

/** Wohin eine Aufgabe führt: zuerst zur Angabe selbst, sonst zum Abschnitt. */
export const placesOf = (i: TodoItem): string[] => [factOf(i), i.part].filter((p): p is string => !!p);

/** Zur Stelle springen – zuerst meine Aufgabe; steht eine nicht auf der Seite, die nächste. */
export function jumpToTodo(items: TodoItem[]): void {
  const sorted = [...items].sort((a, b) => Number(!!b.mine) - Number(!!a.mine));
  jumpToPart(...sorted.flatMap(placesOf));
}
