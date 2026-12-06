'use client';

import { useEffect, useRef, useState, type ElementType, type ReactNode } from 'react';
import { ArrowLeft, GitBranch, Home, Sparkles, ExternalLink, Undo2 } from 'lucide-react';
import type { StatusTone, StatusCfg } from '@/lib/status-tone';
import { TYPE_META } from '@/lib/erp-record';
import type { ErpRecordType, Todo, TodoItem } from '@/types';
import { jumpToTodo, todoChanged, todoTip, useTodoAt } from '@/lib/todo';
import { api } from '@/lib/api';
import { useAction } from '@/lib/use-action';
import { tell } from '@/lib/notice';
import { formatObjectId } from '@/lib/utils';
import { webHref } from '@/lib/web-link';
import { InfoHint } from '@/components/erp/hints';
import { MICRO_LABEL, StatusBadge } from '@/components/erp/fields';

// ►►► **Die Anatomie eines Datensatz-Fensters** – Kopf (`DetailHeader`, `RecordIcon`), Breite
// (`DetailBody`), Seite (`RecordPane` mit Sprungleiste), Abschnitte (`Card`, `SectionSep`),
// Werte (`SPEC`, `SpecSection`, `ReadField`) und Aufgaben (`TodoChip`). ◄◄◄

// ─── Abschnitt: die Einheit einer Datensatz-Seite ─────────────────────────────

/**
 * ►►► **Ein Abschnitt – dieselbe Form wie im Konto** (`.kt-sec`, `components/form/kt-section`). ◄◄◄
 * Links der Titel (daneben ⓘ und die Zahl «zu tun», darunter z. B. «Gespeichert»), rechts die
 * Sache; eine Haarlinie trennt ihn vom vorigen. Kein Kasten, kein Symbol, kein Untertitel. Ist die
 * Sache breit (Diagramme, Tabellen), steht der Titel darüber (`wide`).
 */
export function Card({ title, right, children, info, extra, anchor, wide, jump }: {
  title: string; right?: ReactNode; children: ReactNode;
  /** **Ein Eintrag der Sprungleiste** (`RecordPane`): `true` = der Titel, sonst das kurze Wort. */
  jump?: boolean | string;
  /** ⓘ neben dem Titel – die Erklärung im Hover. */
  info?: string;
  /** Neben dem Titel, z. B. die Zahl «zu tun» (`TodoChip`). */
  extra?: ReactNode;
  /** Sprungziel der Zahl am Symbol (`data-todo`). */
  anchor?: string;
  /** Titel über der Sache statt links daneben – für breiten Inhalt. */
  wide?: boolean;
}) {
  return (
    <section data-todo={anchor} aria-label={title} style={{ scrollMarginTop: 16 }}
      data-jump={jump ? (jump === true ? title : jump) : undefined}
      className={wide ? 'kt-sec erp-sec erp-sec--wide' : 'kt-sec erp-sec'}>
      <div className="kt-sec-h">
        <h2>{title}{info && <InfoHint text={info} />}{extra}</h2>
        {right && <div>{right}</div>}
      </div>
      <div className="kt-body">{children}</div>
    </section>
  );
}

// ─── Breite, Fläche, Seite ──────────────────────────────────────────────────

/**
 * ►►► **Die Breite eines Datensatz-Fensters — EINE Zahl für alle.** ◄◄◄ Ausnahme ist das
 * Prozessbild mit seinen drei Spuren – es misst seine Breite selbst.
 */
export const DETAIL_MAXW = 1040;

/**
 * ►►► **Die Höhe des Kopfs – EINE Zahl für Feed und Datensatz.** ◄◄◄ Der Kopf des Feeds (Suche,
 * Filter) und der Kopf eines Datensatzes sind gleich hoch; ihre Linien treffen sich ohne Versatz.
 */
export const ERP_HEAD_H = 125;

/**
 * Der Inhalt eines Datensatz-Reiters: **zentriert, auf {@link DETAIL_MAXW} begrenzt** – und der
 * Behälter der Abschnitte (`.erp-secs`: sie stapeln sich, wenn er schmal wird).
 */
export function DetailBody({ children, gap, style }: {
  children: ReactNode;
  /** Abstand zwischen den Teilen; ohne ihn stapelt der Aufrufer selbst. */
  gap?: number;
  style?: React.CSSProperties;
}) {
  return (
    <div className="erp-secs" style={{
      maxWidth: DETAIL_MAXW, marginInline: 'auto', width: '100%',
      ...(gap ? { display: 'flex', flexDirection: 'column', gap } : null),
      ...style,
    }}>
      {children}
    </div>
  );
}

/**
 * ►►► **Der Abstand über einer Überschrift – EINE Zahl.** ◄◄◄ So weit steht die erste Überschrift
 * unter dem Kopf bzw. der Sprungleiste, und genau dorthin bringt ein Sprung jeden Abschnitt
 * (`RecordPane`) – gleich viel wie der Abstand zwischen zwei Abschnitten (`.kt-sec`, 56 px).
 */
const PAGE_TOP = 56;

/**
 * ►►► **Die Fläche eines Datensatzes – weiss, eine für alle.** ◄◄◄ Der scrollende Bereich unter dem
 * Kopf; darin `DetailBody` mit den Abschnitten. **Der Abstand oben gehört der Fläche, nicht dem
 * ersten Abschnitt** – was immer zuoberst steht (Abschnitt, Streifen, Feld), steht gleich weit vom
 * Kopf bzw. von der Sprungleiste; der erste Abschnitt trägt darum oben nichts (`.erp-secs`).
 */
export const DETAIL_PANE: React.CSSProperties = {
  flex: 1, overflowY: 'auto', background: 'var(--bg-1)',
  padding: `${PAGE_TOP}px clamp(16px, 4vw, 32px) 96px`,
};

/**
 * ►►► **Die Seite eines Datensatzes – Sprungleiste und Fläche.** ◄◄◄ Jeder Datensatz ist EINE
 * Seite aus Abschnitten (keine Reiter); über der Fläche steht mittig die Sprungleiste wie im
 * Konto (`.kt-nav`). Ihre Einträge stehen an den Abschnitten selbst (`Card.jump`,
 * `SectionSep.jump` → `data-jump`) und werden hier gefunden – kein zweites Verzeichnis, das
 * vom Inhalt abweichen kann. Unter zwei Einträgen bleibt die Leiste weg.
 */
export function RecordPane({ children, label = 'Abschnitte', style }: {
  children: ReactNode; label?: string;
  /** Abweichende Fläche – nur das Prozessbild des Auftrags misst seine Breite selbst. */
  style?: React.CSSProperties;
}) {
  const pane = useRef<HTMLDivElement>(null);
  const { marks, active } = useJumpMarks(pane);
  const go = (i: number) => { const el = marks[i]?.el; if (pane.current && el) jumpTo(pane.current, el); };
  return (
    <>
      {marks.length > 1 && (
        <nav className="kt-nav erp-jump" aria-label={label}>
          <div>
            {marks.map((m, i) => (
              <a key={`${i}-${m.label}`} href="#" aria-current={i === active ? 'true' : undefined}
                onClick={(e) => { e.preventDefault(); go(i); }}>{m.label}</a>
            ))}
          </div>
        </nav>
      )}
      <div ref={pane} style={{ ...DETAIL_PANE, ...style }}>{children}</div>
    </>
  );
}

/** **Erst laden, wenn es ins Bild kommt** – was teuer fragt und weit unten steht (die
 *  Statistik der Website), fragt erst, wenn man hinscrollt; bis dahin hält es seinen Platz. */
export function WhenSeen({ children, height = 480 }: { children: ReactNode; height?: number }) {
  const box = useRef<HTMLDivElement>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = box.current;
    if (!el || seen) return;
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) setSeen(true); }, { rootMargin: '200px' });
    io.observe(el);
    return () => io.disconnect();
  }, [seen]);
  return <div ref={box} style={seen ? undefined : { minHeight: height }}>{seen && children}</div>;
}

/** ►►► **Ein Sprung bewegt nur die Fläche** – nie das Fenster (`scrollIntoView` schöbe jeden
 *  scrollenden Vorfahren mit, beim letzten Abschnitt das ganze ERP unter den Kopf der Website).
 *  Die Überschrift landet {@link PAGE_TOP} unter der Leiste – wie die erste in Ruhe; was der
 *  Abschnitt selbst oben an Abstand trägt, zählt mit. */
function jumpTo(root: HTMLElement, el: HTMLElement) {
  const own = parseFloat(getComputedStyle(el).paddingTop) || 0;
  const top = root.scrollTop + el.getBoundingClientRect().top - root.getBoundingClientRect().top
    - Math.max(0, PAGE_TOP - own);
  root.scrollTo({ top: Math.max(0, top), behavior: 'smooth' });
}

type JumpMark = { label: string; el: HTMLElement };

/** Die Abschnitte mit `data-jump` in der Fläche – neu gelesen, wenn sich der Inhalt ändert –
 *  und welcher gerade oben steht (am Ende der letzte). */
function useJumpMarks(pane: React.RefObject<HTMLDivElement | null>) {
  const [marks, setMarks] = useState<JumpMark[]>([]);
  const [active, setActive] = useState(0);
  useEffect(() => {
    const root = pane.current;
    if (!root) return;
    const read = () => {
      const next = [...root.querySelectorAll<HTMLElement>('[data-jump]')]
        .map((el) => ({ label: el.dataset.jump ?? '', el }));
      setMarks((prev) => (prev.length === next.length && prev.every((m, i) => m.el === next[i].el && m.label === next[i].label)
        ? prev : next));
    };
    const spot = () => {
      const els = [...root.querySelectorAll<HTMLElement>('[data-jump]')];
      if (!els.length) return;
      const top = root.getBoundingClientRect().top + 96;
      const end = root.scrollTop + root.clientHeight >= root.scrollHeight - 4;
      let i = 0;
      els.forEach((el, k) => { if (el.getBoundingClientRect().top <= top) i = k; });
      setActive(end ? els.length - 1 : i);
    };
    read(); spot();
    const mo = new MutationObserver(() => { read(); spot(); });
    mo.observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-jump'] });
    root.addEventListener('scroll', spot, { passive: true });
    return () => { mo.disconnect(); root.removeEventListener('scroll', spot); };
  }, [pane]);
  return { marks, active };
}

export const SPEC = {
  /** auto-fit-Werteraster; `min(100%, …)` kollabiert auf Mobile sauber. */
  grid: {
    display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 240px), 1fr))',
    gap: '22px clamp(18px, 4vw, 40px)',
  } as React.CSSProperties,
};

/**
 * Unterabschnitt einer Spezifikations-Karte: 32-px-Symbol + Titel über einer Haarlinie,
 * darunter das Werte-Raster. Gliedert eine Karte, ohne eine zweite Karte zu öffnen.
 */
export function SpecSection({ icon: Icon, title, children }: {
  icon: ElementType; title: string; children: ReactNode;
}) {
  return (
    <div style={{ marginBottom: 8 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 11, paddingBottom: 14, margin: '18px 0 20px', borderBottom: '1px solid var(--border-1)' }}>
        <span style={{ ...SPEC_ICO, width: 32, height: 32 }}><Icon size={16} /></span>
        <h3 style={{ font: '600 16px var(--font-display)', letterSpacing: '-.01em', margin: 0, flex: 1, color: 'var(--fg-1)' }}>{title}</h3>
      </div>
      <div style={SPEC.grid}>{children}</div>
    </div>
  );
}

const SPEC_ICO: React.CSSProperties = {
  width: 34, height: 34, borderRadius: 'var(--r-sm)', background: 'var(--accent-soft)', color: 'var(--accent)',
  display: 'flex', alignItems: 'center', justifyContent: 'center', flex: 'none',
};

function linkHost(href: string): string {
  try { return new URL(href).hostname.replace(/^www\./, ''); } catch { return href; }
}

/** Read-only-Feld: kleines Symbol + Versalien-Overline + kräftiger Wert. Optional
 *  Einheit/mono, Link (`value` oder Host + Pfeil – nur ins Web, sonst Text) oder ⓘ-Hinweis bei
 *  abgeleiteten Werten. */
export function ReadField({ icon: Icon, label, value, unit, mono, full, autoHint, link }: {
  icon?: ElementType; label: string; value?: ReactNode; unit?: string;
  mono?: boolean; full?: boolean; autoHint?: string; link?: string;
}) {
  const href = webHref(link);
  return (
    <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start', gridColumn: full ? '1 / -1' : undefined }}>
      {Icon && (
        <span style={{ width: 22, height: 22, color: 'var(--fg-4)', display: 'flex', alignItems: 'center', justifyContent: 'center', flex: 'none', marginTop: 2 }}>
          <Icon size={18} />
        </span>
      )}
      <div style={{ minWidth: 0, flex: 1 }}>
        <div style={{ ...MICRO_LABEL, display: 'flex', alignItems: 'center', gap: 5 }}>
          {label}
          {autoHint && <span style={{ display: 'inline-flex', color: 'var(--fg-4)', cursor: 'help' }} data-tip={autoHint}><Sparkles size={12} /></span>}
        </div>
        {href ? (
          <a href={href} target="_blank" rel="noreferrer"
            style={{ display: 'inline-flex', alignItems: 'center', gap: 6, marginTop: 6, font: '600 14.5px var(--font-body)', color: 'var(--accent-ink)' }}>
            {value ?? linkHost(href)} <ExternalLink size={13} />
          </a>
        ) : (
          <div style={{ font: '600 15.5px var(--font-body)', color: 'var(--fg-1)', marginTop: 6, lineHeight: 1.35, overflowWrap: 'anywhere', ...(mono ? { fontFamily: 'var(--font-mono)', fontVariantNumeric: 'tabular-nums', fontSize: 14.5 } : null) }}>
            {value ?? link}{unit && <span style={{ font: '500 13px var(--font-body)', color: 'var(--fg-3)', marginLeft: 3 }}>{unit}</span>}
          </div>
        )}
      </div>
    </div>
  );
}

/** ►►► **Ein Zeichen am Symbol – eine Form für alle.** ◄◄◄ Unten rechts, was der Datensatz
 *  **ist** (eigene Gesellschaft, Abweichung), oben rechts, was **zu tun** ist; ab zehn «9+». */
function IconMark({ corner, size, bg, tip, children, list, onClick }: {
  corner: 'top' | 'bottom'; size: number; bg: string; tip: string; children: ReactNode;
  /** Mehrzeiliger Hover (je Abschnitt eine Zeile). */
  list?: boolean;
  /** Klick springt zur Stelle (nur im Kopf). */
  onClick?: () => void;
}) {
  return (
    <span className="tabular-nums" data-tip={tip} aria-label={tip}
      data-tip-list={list ? '' : undefined} data-tip-pos={list ? 'bottom' : undefined}
      role={onClick ? 'button' : undefined} tabIndex={onClick ? 0 : undefined}
      onClick={onClick ? (e) => { e.stopPropagation(); onClick(); } : undefined}
      onKeyDown={onClick ? (e) => { if (e.key === 'Enter') onClick(); } : undefined}
      style={{
        position: 'absolute', right: -3, [corner]: -3, cursor: onClick ? 'pointer' : undefined, zIndex: 1,
        minWidth: size, height: size, padding: '0 3px', borderRadius: 999,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: bg, color: '#fff', font: `700 ${Math.round(size * 0.66)}px/1 var(--font-body)`,
        // Der Ring hebt das Zeichen von jeder Symbolfarbe ab.
        boxShadow: '0 0 0 2px var(--bg-1)',
      }}>
      {children}
    </span>
  );
}

/** ►►► **Das rote Zeichen an der Stelle** – dieselbe Form wie am Symbol, nur inline: am
 *  Abschnitt, am Prozessschritt. Ohne Aufgabe steht nichts da. Ist es **meine** Aufgabe, ist
 *  das Zeichen der Knopf «Abgeben» (beim Darüberfahren) – ein Klick, ohne Grund. ◄◄◄ */
export function TodoChip({ items, size = 16 }: { items: TodoItem[]; size?: number }) {
  const { busy, run } = useAction();
  const n = items.length;
  if (!n) return null;
  const mine = items.find((i) => i.mine);
  const orphan = !mine && items.every((i) => i.orphan);
  const style: React.CSSProperties = {
    minWidth: size, height: size, padding: '0 4px', borderRadius: 999, display: 'inline-flex',
    alignItems: 'center', justifyContent: 'center', color: '#fff', letterSpacing: 0, border: 0,
    background: 'var(--inexxio-red)', font: `700 ${Math.round(size * 0.66)}px/1 var(--font-body)`,
  };
  const text = orphan ? '!' : n > 9 ? '9+' : n;
  if (!mine) {
    return <span className="tabular-nums" data-tip={todoTip(items)} aria-label={todoTip(items)} style={style}>{text}</span>;
  }
  const give = async () => {
    if (await run(() => api.handTask(mine.key), tell('Aufgabe', 'Nicht abgegeben'))) todoChanged();
  };
  return (
    <button type="button" className="tabular-nums erp-todo-give" data-tip="Abgeben" aria-label="Zu tun – abgeben"
      disabled={busy} onClick={give} style={{ ...style, cursor: 'pointer' }}>
      <span className="erp-todo-n">{text}</span>
      <Undo2 className="erp-todo-u" size={Math.round(size * 0.7)} aria-hidden />
    </button>
  );
}

/** ►► **Eine Stelle mit Sprungziel und rotem Zeichen** – für Bauteile, die selbst keinen Kopf
 *  dafür haben (Wiederholung, Rechtstexte, Kommunikation). Ohne Aufgabe steht kein Zeichen da. ◄◄ */
export function TodoAt({ part, objectId, children }: {
  part: string; objectId: number | null | undefined; children: ReactNode;
}) {
  const items = useTodoAt(part, objectId ?? null);
  return (
    <div data-todo={part} style={{ position: 'relative', scrollMarginTop: 16 }}>
      {items.length > 0 && (
        <span style={{ position: 'absolute', top: -8, right: -8, zIndex: 2 }}>
          <TodoChip items={items} size={20} />
        </span>
      )}
      {children}
    </div>
  );
}

/** ►►► **Hier beginnt ein Bereich** – Haarlinie und Titel wie ein Abschnitt (`Card`), die Sache
 *  folgt darunter in voller Breite (Verlauf, Zahlungen, Dokumente); daneben die Zahl «zu tun». */
export function SectionSep({ label, todo, anchor, tip, jump }: {
  label: string; todo?: TodoItem[]; anchor?: string;
  /** Ein Eintrag der Sprungleiste – wie `Card.jump`. */
  jump?: boolean | string;
  /** Was der Bereich ist – im Hover am Wort, nicht als Zeile darunter. */
  tip?: string;
}) {
  return (
    <div className="erp-sep" role="separator" aria-label={label} data-todo={anchor}
      data-jump={jump ? (jump === true ? label : jump) : undefined}>
      <h2 {...(tip ? { 'data-tip': tip } : {})}>{label}</h2>
      {todo && <TodoChip items={todo} />}
    </div>
  );
}

/**
 * **Das Symbol eines Datensatzes — EINE Komponente für Feed und Detail-Kopf.** Alles aus
 * `TYPE_META`, nur die Grösse variiert; ein Benutzer ist rund. Die Abweichung ist ein
 * Zeichen am Symbol, kein Textlabel.
 */
export function RecordIcon({ type, size, photoUrl, initials, deviation, own, todo, onTodo }: {
  type: ErpRecordType;
  size: number;
  photoUrl?: string | null;
  initials?: string;
  deviation?: boolean;
  /** Eine **unserer** Gesellschaften – dieselbe Form wie die Abweichung: ein Zeichen
   *  am Symbol, kein Text daneben. */
  own?: boolean;
  /** **Was zu tun ist** (`lib/todo`) – Zahl oben rechts, rot wenn dringend, Hover je Abschnitt. */
  todo?: Todo | null;
  /** Klick auf die Zahl (Kopf): zur ersten Stelle springen. */
  onTodo?: () => void;
}) {
  const meta = TYPE_META[type];
  const Icon = meta.icon;
  const round = type === 'user';
  const mark = Math.max(14, Math.round(size * 0.4));
  return (
    <div style={{ position: 'relative', width: size, height: size, flex: 'none' }}>
      <div style={{
        width: '100%', height: '100%', overflow: 'hidden',
        borderRadius: round ? '50%' : 'var(--r-md)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: photoUrl ? 'transparent' : meta.bg,
        color: meta.fg,
        font: `700 ${Math.round(size * 0.34)}px var(--font-body)`,
      }}>
        {photoUrl
          // eslint-disable-next-line @next/next/no-img-element
          ? <img src={photoUrl} alt="" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
          : initials || <Icon size={Math.round(size * 0.46)} />}
      </div>
      {own && (
        <IconMark corner="bottom" size={mark} bg="var(--accent)"
          tip="Eigenes Unternehmen – eine unserer Gesellschaften">
          <Home size={Math.round(mark * 0.62)} />
        </IconMark>
      )}
      {deviation && (
        <IconMark corner="bottom" size={mark} bg="var(--warning)"
          tip="Abweichung – dieser Auftrag hat Einzelinstanzen aus einem laufenden Auftrag übernommen">
          <GitBranch size={Math.round(mark * 0.62)} />
        </IconMark>
      )}
      {!!todo?.count && (
        <IconMark corner="top" size={mark} onClick={onTodo}
          bg="var(--inexxio-red)" tip={todoTip(todo.items)}>
          {todo.orphan ? '!' : todo.count > 9 ? '9+' : todo.count}
        </IconMark>
      )}
    </div>
  );
}

/**
 * **Der EINE Kopf jedes Datensatz-Fensters** – dieselbe Aussage wie im Feed:
 *
 *     [Symbol]  TYP (Eyebrow)
 *               **Name**
 *               Objektnummer · Symbol-Aktionen · Status-Aktionen        [Status rechts]
 */
export function DetailHeader({
  type, photoUrl, initials, deviation, own, todo, title, placeholder = 'Ohne Bezeichnung',
  objectId, objectIdText, objectIdHint, actions, status, right, onBack, children,
}: {
  /** **Der Datensatztyp — und sonst nichts**: Symbol, Farbe und Eyebrow aus `TYPE_META`. */
  type: ErpRecordType;
  /** Rundes Foto statt des Symbol-Kastens (Benutzer). Die Geometrie steht hier. */
  photoUrl?: string | null;
  /** Fällt das Foto weg: Initialen im selben runden Kasten. */
  initials?: string;
  /** **Abweichung** – ein Zeichen am Symbol, siehe `RecordIcon`. */
  deviation?: boolean;
  /** **Eigenes Unternehmen** – ein Zeichen am Symbol wie die Abweichung. */
  own?: boolean;
  /** **Was zu tun ist** – die Zahl am Symbol, siehe `RecordIcon`; ein Klick springt hin. */
  todo?: Todo | null;
  /** `null` = dieser Datensatz hat (noch) keinen Namen → Platzhalter, kursiv. */
  title: string | null;
  placeholder?: string;
  objectId?: number | null;
  /** Ersetzt die formatierte Objektnummer (z. B. «—» beim Anlegen, solange es sie nicht gibt). */
  objectIdText?: string;
  /** Erklärung dazu – im **Hover**, nicht in der Fläche. */
  objectIdHint?: string;
  /** Symbol-/Status-Aktionen – stehen bei der Objektnummer. */
  actions?: ReactNode;
  /** Der Zustand – **immer** als `StatusBadge`, überall gleich. */
  status?: StatusCfg;
  /** Rechte Spalte NEBEN dem Status (Speicher-Anzeige, «Abbrechen» beim Anlegen). */
  right?: ReactNode;
  onBack?: () => void;
  /** Banner unter der Kopfzeile. */
  children?: ReactNode;
}) {
  const meta = TYPE_META[type];
  return (
    <div style={DH.head}>
      {/* Das Band ist so hoch wie der Kopf des Feeds (`ERP_HEAD_H`); der Inhalt steht in der Mitte. */}
      <div style={DH.band}>
      {onBack && (
        <button onClick={onBack} className="flex items-center gap-1 text-sm mb-3 md:hidden" style={{ color: 'var(--accent)' }}>
          <ArrowLeft size={15} /> Zurück
        </button>
      )}
      <div style={DH.top}>
        <RecordIcon type={type} size={56} photoUrl={photoUrl} initials={initials}
          deviation={deviation} own={own} todo={todo}
          onTodo={todo ? () => jumpToTodo(todo.items) : undefined} />
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ ...DH.eyebrow, color: meta.fg }}>{meta.label}</div>
          <h1 style={{ ...DH.title, ...(title ? null : DH.titleEmpty) }}>{title ?? placeholder}</h1>
          <div style={DH.sub}>
            <span style={DH.subN} data-tip={objectIdHint} data-tip-pos="bottom">
              {objectIdText ?? formatObjectId(objectId)}
            </span>
            {actions}
          </div>
        </div>
        {(right || status) && (
          <div style={DH.right}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              {right}
              {/* Etwas grösser als im Feed: eine der drei Hauptaussagen des Kopfs. */}
              {status && <StatusBadge cfg={status} size={11.5} />}
            </div>
          </div>
        )}
      </div>
      {children}
      </div>
    </div>
  );
}

/** Status-Aktion in der Kopf-Aktionszeile – **exakt so hoch wie die 28-px-Symbolknöpfe**,
 *  damit die Zeile nicht springt. */
export function HeaderAction({ label, tone = 'primary', hint, disabled, onClick }: {
  label: string; tone?: StatusTone; hint?: string; disabled?: boolean; onClick: () => void;
}) {
  return (
    <button type="button"
      className={`erp-actbtn ${tone === 'primary' ? 'erp-actbtn-primary' : 'erp-actbtn-neutral'}`}
      style={{ height: 28, padding: '0 12px', fontSize: 12 }}
      data-tip={hint} data-tip-pos="bottom"
      disabled={disabled} onClick={onClick}>
      {label}
    </button>
  );
}

/** Trennstrich zwischen Aktionsgruppen im Kopf (Objektnummer | Symbole | Status-Aktion). */
export function HeaderSep() {
  return <span style={DH.idsep} />;
}

export const DH: Record<string, React.CSSProperties> = {
  head: {
    // Weiss mit Haarlinie; mit Reitern liegt ihr Aktiv-Balken auf dieser Linie.
    padding: '0 clamp(14px, 4vw, 28px)', borderBottom: '1px solid var(--border-1)',
    background: 'var(--bg-1)', flexShrink: 0,
  },
  band: {
    minHeight: ERP_HEAD_H - 1, padding: '14px 0', boxSizing: 'border-box',
    display: 'flex', flexDirection: 'column', justifyContent: 'center',
  },
  top: { display: 'flex', alignItems: 'flex-start', gap: 'clamp(10px, 3vw, 16px)', flexWrap: 'wrap' },
  eyebrow: {
    font: 'var(--overline)', letterSpacing: 'var(--tracking-overline)',
    // Die Farbe ist die der Datensatz-Art (`TYPE_META.fg`) – Rot steht nie in einer Überschrift.
    textTransform: 'uppercase', marginBottom: 6,
  },
  title: {
    // **Einzelangaben, KEINE `font`-Kurzschreibweise**: fällt die Überschreibung `titleEmpty`
    // weg, setzt React die Longhand auf `''` – aus einer Kurzschreibweise käme der Wert nicht zurück.
    fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 26,
    letterSpacing: '-.03em', margin: 0, lineHeight: 1.05,
    color: 'var(--fg-1)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
  },
  titleEmpty: { color: 'var(--fg-4)', fontStyle: 'italic', fontWeight: 700 },
  sub: { display: 'flex', alignItems: 'center', gap: 9, marginTop: 9, flexWrap: 'wrap' },
  subN: { fontFamily: 'var(--font-mono)', fontVariantNumeric: 'tabular-nums', color: 'var(--fg-3)', fontSize: 13 },
  idsep: { width: 1, height: 16, background: 'var(--border-2)', margin: '0 2px' },
  right: { display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: 12, flex: 'none' },
};
