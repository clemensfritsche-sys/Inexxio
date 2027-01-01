'use client';

import { useId, useState, type ReactNode } from 'react';
import { ArrowRight, Boxes, Check, ChevronDown, Clock, LockKeyhole, Plus } from 'lucide-react';
import type { Aside, Lock, Point } from '@/lib/order-line';
import type { TodoItem } from '@/types';
import { todoTip } from '@/lib/todo';
import { TodoChip, useFold } from '@/components/erp/detail-frame';
import { Quiet } from '@/components/erp/hints';
import { IdentText } from '@/components/erp/ident-text';

/**
 * ►►► **Die Linie** (Auftrag und Vorlage, dieselben Bausteine) ◄◄◄ – senkrecht, am Handy gleich: Start, Punkte, Ende.
 * **Was dazukommt, steht auf der Linie; was schiefgeht, steht daneben.** Je Punkt ein Kasten mit Zeichen, Name und einer
 * Tatsache; ein Tipp öffnet ihn an Ort und Stelle. Welche Punkte es gibt, sagt `lib/order-line`.
 */
export function Line({ children, label, asides, wide }: { children: ReactNode; label: string; asides: boolean; /** Zum Bearbeiten: Platz für die Felder. */ wide?: boolean }) {
  return <ol className={`erp-path${asides ? ' has-side' : ''}${wide ? ' is-wide' : ''}`} aria-label={label}>{children}</ol>;
}

/** Start und Ende. */
export function LineCap({ children, done }: { children: ReactNode; done: boolean }) {
  return <li className="erp-path-cap" data-done={done || undefined}><span>{children}</span></li>;
}

/** **Das Stück Linie zwischen zwei Punkten** – dunkel, was zurückgelegt ist; darauf das Schloss oder das «+». */
export function LineLink({ done, lock, children }: { done?: boolean; lock?: Lock; children?: ReactNode }) {
  const held = lock && (
    <span className="erp-path-lock">
      <b><LockKeyhole size={12} aria-hidden /> {lock.word}</b>
      {lock.sentence && <span><IdentText text={lock.sentence} /></span>}
    </span>
  );
  return <li className="erp-path-link" data-done={done || undefined}>{held}{children}</li>;
}

/** Das «+» auf der Linie – an der Vorlage nach dem letzten Schritt mit Wort. */
export function LineInsert({ word, onClick }: { word?: string; onClick: () => void }) {
  const tip = word ? undefined : 'Schritt hier einfügen';
  return (
    <button type="button" className={word ? 'erp-path-add has-word' : 'erp-path-add'} aria-label={tip} data-tip={tip} onClick={onClick}>
      <span><Plus size={14} aria-hidden />{word}</span>
    </button>
  );
}

const SAID: Record<Point['state'], string> = { done: 'fertig', now: 'jetzt dran', wait: 'wartet', later: 'kommt noch', gone: 'entfällt' };

/** Das Zeichen: Arbeit ein Kreis mit Nummer, Geld ein Quadrat, Ware ein Quadrat mit Pfeil; fertig ein Haken. */
function Mark({ point: p }: { point: Point }) {
  const sign = p.state === 'done' ? <Check size={16} strokeWidth={2.5} aria-hidden />
    : p.state === 'wait' ? <Clock size={15} aria-hidden />
      : p.kind === 'step' ? p.place : p.kind === 'out' ? <ArrowRight size={15} aria-hidden /> : p.kind === 'pieces' ? <Boxes size={15} aria-hidden /> : 'CHF';
  return <span className="erp-path-mark ix-tnum" role="img" aria-label={SAID[p.state]}>{sign}</span>;
}

/**
 * **Ein Punkt** – der Kopf ist der Knopf, die Sache darin klappt auf; daneben, was hier schiefging. `start`: offen, solange die
 * Person nichts anderes wählt. `anchor` ist das Sprungziel (`data-todo`), `todo` was hier zu tun ist (zu: ein roter Punkt; offen: mit «Nehmen»), `field` das Feld einer Abweisung.
 */
export function LinePoint({ point, start, lead, anchor, todo = [], field, children }: {
  point: Point; start: boolean;
  /** Der eine Punkt, der jetzt dran ist – sein Zeichen ist rot. */
  lead?: boolean;
  anchor?: string; todo?: TodoItem[]; field?: string; children: (open: boolean) => ReactNode;
}) {
  // Wer hier etwas eingibt, dem klappt der Punkt nicht zu, wenn inzwischen ein anderer dran ist.
  const [typed, setTyped] = useState(false);
  const { ref, open, toggle } = useFold<HTMLLIElement>(start || (typed && point.state !== 'done' && point.state !== 'gone'));
  const body = useId();
  return (
    <li ref={ref} className="erp-pt" data-kind={point.kind} data-state={point.state} data-lead={lead || undefined} data-todo={anchor} data-field={field} data-fold={open ? 'open' : 'closed'}>
      <div className="erp-pt-box">
        <div className="erp-pt-h">
          <button type="button" className="erp-pt-btn" aria-expanded={open} aria-controls={body} aria-current={point.state === 'now' ? 'step' : undefined} onClick={toggle}>
            <Mark point={point} />
            <span className="erp-pt-text">
              <b>{point.name}{point.only && ' '}{point.only && <i className="erp-pt-only">nur hier</i>}</b>
              {point.fact && <span className={point.loud ? 'is-loud' : undefined}><IdentText text={point.fact} /></span>}
            </span>
            {point.count && <span className="erp-pt-count ix-tnum">{point.count}</span>}
            {todo.length > 0 && !lead && <i className="erp-pt-todo" role="img" data-tip={todoTip(todo)} aria-label="zu tun" />}
            <ChevronDown size={16} aria-hidden className="erp-fold-chev" />
          </button>
        </div>
        <div className="erp-pt-body" id={body} hidden={!open} onInput={() => setTyped(true)}>
          {todo.length > 0 && <div><TodoChip items={todo} /></div>}
          {point.only && <Quiet><IdentText text={`Nur in diesem Auftrag. ${[point.only.reason, point.only.who].filter(Boolean).join(' | ')}`} /></Quiet>}
          {children(open)}
        </div>
      </div>
      {point.aside.length > 0 && <div className="erp-pt-side">{point.aside.map((a) => <Beside key={a.key} a={a} />)}</div>}
    </li>
  );
}

/** Daneben: was schiefging oder anders lief – mit Grund und Name; bernstein, solange es offen ist, sonst grau. */
function Beside({ a }: { a: Aside }) {
  return (
    <div className="erp-aside" data-open={a.open || undefined}>
      <b><IdentText text={a.title} /></b>
      {a.reason && <span><IdentText text={a.reason} /></span>}
      {a.who && <small><IdentText text={a.who} /></small>}
    </div>
  );
}

/** **Zugeklappt in einem Punkt** – was man nur manchmal braucht: das Protokoll, was schon hinaus ist. */
export function LineFold({ label, said, start = false, children }: { label: string; said?: string; start?: boolean; children: ReactNode }) {
  const { ref, open, toggle } = useFold<HTMLDivElement>(start);
  const body = useId();
  return (
    <div ref={ref} data-fold={open ? 'open' : 'closed'}>
      <button type="button" className="erp-more" aria-expanded={open} aria-controls={body} onClick={toggle}>
        <ChevronDown size={14} aria-hidden className="erp-fold-chev" /> {label}{said && <span>{said}</span>}
      </button>
      <div id={body} hidden={!open}><div className="erp-path-fold">{children}</div></div>
    </div>
  );
}
