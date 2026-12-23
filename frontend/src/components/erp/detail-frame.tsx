'use client';

import { createContext, useContext, useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import { ArrowLeft, ChevronDown, ExternalLink, Hand, Home, Undo2, X, type LucideIcon } from 'lucide-react';
import type { StatusCfg } from '@/lib/status-tone';
import { TYPE_META } from '@/lib/erp-record';
import type { ErpRecordType, Todo, TodoItem } from '@/types';
import { PAGE_TOP, UNFOLD, jumpTo } from '@/lib/jump';
import { TodoContext, jumpToTodo, sectionItems, todoTip, useTodoAt } from '@/lib/todo';
import { formatObjectId } from '@/lib/utils';
import { webHref } from '@/lib/web-link';
import { InfoHint } from '@/components/erp/hints';
import { StatusBadge } from '@/components/erp/fields';
import { ActionButton } from '@/components/erp/ui/action';
import { api } from '@/lib/api';
import { tell } from '@/lib/notice';
import { useAction } from '@/lib/use-action';

// ►►► **Die Anatomie eines Datensatz-Fensters** – Kopf (`DetailHeader`, `RecordIcon`), Breite
// (`DetailBody`), Seite (`RecordPane` mit Sprungleiste), Abschnitte (`Card`, `SectionSep`),
// Werte (`ReadField`) und Aufgaben (`TodoChip`). ◄◄◄

// ─── Abschnitt: die Einheit einer Datensatz-Seite ─────────────────────────────

/**
 * ►►► **Ein Abschnitt – dieselbe Form wie im Konto** (`.kt-sec`, `components/form/kt-section`). ◄◄◄
 * Links der Titel (daneben ⓘ und die Zahl «zu tun», darunter z. B. «Gespeichert»), rechts die
 * Sache; eine Haarlinie trennt ihn vom vorigen. Kein Kasten, kein Symbol, kein Untertitel. Ist die
 * Sache breit (Diagramme, Tabellen), steht der Titel darüber (`wide`).
 */
/** **Das Kästchen vor einem Titel** – weisses Symbol auf Schwarz, in der schwarzen Kachel umgekehrt. Sichtbar nur auf der
 *  Kachelseite (`.erp-tiles`): dieselben Abschnitte stehen anderswo ohne Symbol. */
export function TileIcon({ icon: Icon }: { icon: LucideIcon }) {
  return <span className="erp-ic" aria-hidden><Icon size={18} strokeWidth={1.75} /></span>;
}

export function Card({ title, icon, right, children, info, extra, anchor, wide, jump, fold, dark, dashed }: {
  title: string; right?: ReactNode; children: ReactNode;
  /** Das Symbol vor dem Titel – **auf der Kachelseite** (`TileIcon`). */
  icon?: LucideIcon;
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
  /** Am Handy zugeklappt, wo die Seite es will (`FoldPage`): die EINE Zeile, die den Stand sagt, und die Aufgaben-Teile
   *  (`data-todo`) darin – ihr rotes Zeichen steht dann im Kopf. Ohne `FoldPage` wirkungslos. */
  fold?: { line: ReactNode; parts?: string[] };
  /** **Nur auf der Kachelseite** (`DetailBody tiles`): die eine schwarze Kachel mit dem Wichtigsten. */
  dark?: boolean;
  /** Nur auf der Kachelseite: gestrichelt – hier fehlt noch etwas, die Kachel bietet es an. */
  dashed?: boolean;
}) {
  const page = useContext(FoldPage);
  const folds = !!page && !!fold;
  const { ref, open, toggle } = useFold<HTMLElement>(!folds || page.lead === title);
  const body = useId();
  return (
    <section ref={ref} data-todo={anchor} aria-label={title} style={{ scrollMarginTop: 16 }}
      data-jump={jump ? (jump === true ? title : jump) : undefined}
      data-fold={folds ? (open ? 'open' : 'closed') : undefined}
      className={['kt-sec erp-sec', wide && 'erp-sec--wide', dark && 'erp-sec--dark', dashed && 'erp-sec--dashed'].filter(Boolean).join(' ')}>
      <div className="kt-sec-h">
        {icon && <TileIcon icon={icon} />}
        <h2>{title}{info && <InfoHint text={info} />}{extra}</h2>
        {folds && (
          <button type="button" className="erp-fold" aria-expanded={open} aria-controls={body}
            aria-label={`${title} ${open ? 'zuklappen' : 'aufklappen'}`} onClick={toggle}>
            <span className="erp-fold-line">{fold.line}</span>
            <FoldMarks object={page.object} parts={fold.parts} />
            <ChevronDown size={18} aria-hidden className="erp-fold-chev" />
          </button>
        )}
        {right && <div className="erp-sec-right">{right}</div>}
      </div>
      <div className="kt-body" id={body}>{children}</div>
    </section>
  );
}

/**
 * ►►► **Zuklappen – EINE Stelle** (Zielbild 7.3; Klickprüfung H15, 22.12.2026). ◄◄◄ `FoldPage` sagt, dass die
 * Abschnitte dieser Seite am Handy zugeklappt sind (bis 767 px, `.erp-fold`) – ausser `lead`, der Abschnitt, an dem
 * gerade gearbeitet wird. Heute nur der Auftrag. **Zugeklappt ist nur Darstellung**: der Inhalt bleibt im Baum
 * (Eingaben, Abfragen, offene Formulare leben weiter). Ein Sprung (`lib/jump`) öffnet, was um sein Ziel zu ist.
 */
export const FoldPage = createContext<{ lead: string | null; object: number } | null>(null);

/** Offen oder zu – umgeschaltet von Hand, geöffnet von einem Sprung (`UNFOLD` am Element mit `data-fold`). `start`
 *  zählt, bis die Person selbst umschaltet (eine Schrittzeile folgt so dem Ablauf). */
export function useFold<T extends HTMLElement>(start: boolean) {
  const ref = useRef<T>(null);
  const [own, setOwn] = useState<boolean | null>(null);
  const open = own ?? start;
  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    // Was ohnehin offen ist, bleibt vom Ablauf geführt – ein Sprung ist keine Wahl.
    const unfold = () => setOwn((o) => ((o ?? start) ? o : true));
    el.addEventListener(UNFOLD, unfold);
    return () => el.removeEventListener(UNFOLD, unfold);
  }, [start]);
  return { ref, open, toggle: () => setOwn(!open) };
}

/** Das rote Zeichen im zugeklappten Kopf – nur die Zahl; «Nehmen» steht darin an der Stelle. */
function FoldMarks({ object, parts }: { object: number; parts?: string[] }) {
  const items = sectionItems(useContext(TodoContext).get(object), ...(parts ?? []));
  return items.length ? <span className="erp-fold-mark"><TodoMark items={items} /></span> : null;
}

// ─── Breite, Fläche, Seite ──────────────────────────────────────────────────

/**
 * ►►► **Die Breite eines Datensatz-Fensters — EINE Zahl für alle.** ◄◄◄ */
const DETAIL_MAXW = 1040;
/** Die Kachelseite nutzt mehr Breite: ihre Abschnitte stehen nebeneinander. */
const TILES_MAXW = 1240;

/**
 * ►►► **Die Höhe des Kopfs – EINE Zahl für Feed und Datensatz.** ◄◄◄ Der Kopf des Feeds (Suche,
 * Filter) und der Kopf eines Datensatzes sind gleich hoch; ihre Linien treffen sich ohne Versatz.
 */
export const ERP_HEAD_H = 125;

/**
 * Der Inhalt eines Datensatz-Reiters: **zentriert, auf {@link DETAIL_MAXW} begrenzt** – und der
 * Behälter der Abschnitte (`.erp-secs`: sie stapeln sich, wenn er schmal wird).
 */
export function DetailBody({ children, gap, tiles }: {
  children: ReactNode;
  /** ►► **Die Kachelseite** (Inhaber 23.12.2026, zuerst nur das Unternehmen): jeder Abschnitt ist eine hellgraue Kachel auf
   *  weissem Grund, der Titel darüber; nebeneinander stehen sie in einer `TileRow`. Dazu `RecordPane tiles`. ◄◄ */
  tiles?: boolean;
  /** Abstand zwischen den Teilen; ohne ihn stapelt der Aufrufer selbst. */
  gap?: number;
}) {
  return (
    <div className={tiles ? 'erp-secs erp-tiles' : 'erp-secs'} style={{
      maxWidth: tiles ? TILES_MAXW : DETAIL_MAXW, marginInline: 'auto', width: '100%',
      ...(gap ? { display: 'flex', flexDirection: 'column', gap } : null),
    }}>
      {children}
    </div>
  );
}

/** **Kacheln nebeneinander** (`DetailBody tiles`) – `cols` ist ihr Verhältnis auf zwölf Spalten («5-7», «8-4», «4-4-4» …); im
 *  schmalen Fenster stehen sie untereinander. Mehrere Kacheln in einer Spalte: `TileStack`. */
export function TileRow({ cols, children }: { cols?: '5-7' | '7-5' | '8-4' | '4-8' | '6-6' | '4-4-4'; children: ReactNode }) {
  return <div className={cols ? `erp-tilerow is-${cols}` : 'erp-tilerow'}>{children}</div>;
}
export function TileStack({ children }: { children: ReactNode }) {
  return <div className="erp-tilestack">{children}</div>;
}

/**
 * ►►► **Die Fläche eines Datensatzes – weiss, eine für alle.** ◄◄◄ Der scrollende Bereich unter dem
 * Kopf; darin `DetailBody` mit den Abschnitten. **Der Abstand oben gehört der Fläche, nicht dem
 * ersten Abschnitt** – was immer zuoberst steht (Abschnitt, Streifen, Feld), steht gleich weit vom
 * Kopf bzw. von der Sprungleiste; der erste Abschnitt trägt darum oben nichts (`.erp-secs`).
 */
/** **Das eine Fenster** – die Kennung des Detailfensters im Feed (`detail-pane`). Ein Blatt
 *  (Dokument-Entwurf, Vorschau eines Papiers, `document-draft.Sheet`) legt sich dort hinein,
 *  nie über die ganze Seite. */
export const DETAIL_HOST = 'erp-detail';

export const DETAIL_PANE: React.CSSProperties = {
  // Quer steht die Seite fest: was zu breit ist, bricht um oder scrollt in sich selbst.
  flex: 1, overflowY: 'auto', overflowX: 'hidden', background: 'var(--bg-1)',
  padding: `${PAGE_TOP}px clamp(16px, 4vw, 32px) 96px`,
};

/** Dieselbe weisse Fläche für die Kachelseite, mit weniger Rand: die Kacheln sind hellgrau. */
export const TILES_PANE: React.CSSProperties = {
  ...DETAIL_PANE, padding: 'clamp(12px, 2vw, 20px) clamp(12px, 2vw, 20px) 96px',
};

/**
 * ►►► **Die Seite eines Datensatzes – Sprungleiste und Fläche.** ◄◄◄ Jeder Datensatz ist EINE
 * Seite aus Abschnitten (keine Reiter). **Die Sprungleiste steht im Kopf** (`DetailHeader`, unten
 * auf seiner Haarlinie, der aktive Eintrag unterstrichen) – kein eigenes Band über der Fläche.
 * Ihre Einträge stehen an den Abschnitten selbst (`Card.jump`, `SectionSep.jump` → `data-jump`)
 * und werden hier gefunden – kein zweites Verzeichnis, das vom Inhalt abweichen kann. Unter zwei
 * Einträgen bleibt die Leiste weg. Ohne Kopf daneben steht sie über der Fläche. **Auf der Kachelseite
 * ist sie Glas** (`.erp-glassnav`): sie klebt oben in der Fläche, die Seite gleitet darunter durch.
 */
export function RecordPane({ children, tiles }: { children: ReactNode; tiles?: boolean }) {
  const pane = useRef<HTMLDivElement>(null);
  const { marks, active } = useJumpMarks(pane);
  // Der Platz im Kopf: der Kopf ist ein Geschwister der Fläche (`DetailHeader` davor).
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  useLayoutEffect(() => {
    setSlot(pane.current?.parentElement?.querySelector<HTMLElement>(':scope > .erp-head .erp-head-jump') ?? null);
  }, []);
  const go = (i: number) => { const el = marks[i]?.el; jumpTo(el); };
  const links = marks.map((m, i) => (
    <a key={`${i}-${m.label}`} href="#" aria-current={i === active ? 'true' : undefined}
      onClick={(e) => { e.preventDefault(); go(i); }}>{m.label}</a>
  ));
  const glass = tiles && marks.length > 1;
  const nav = marks.length > 1 && !tiles && (slot
    ? createPortal(<nav aria-label="Abschnitte">{links}</nav>, slot)
    : <nav className="kt-nav erp-jump" aria-label="Abschnitte"><div>{links}</div></nav>);
  return (
    <>
      {nav}
      <div ref={pane} data-record-pane="" className={glass ? 'has-glassnav' : undefined} style={tiles ? TILES_PANE : DETAIL_PANE}>
        {glass && <nav className="erp-glassnav" aria-label="Abschnitte">{links}</nav>}
        {children}
      </div>
    </>
  );
}

/** **Erst laden, wenn es ins Bild kommt** – was teuer fragt und weit unten steht (die
 *  Statistik der Website), fragt erst, wenn man hinscrollt; bis dahin hält es seinen Platz. */
export function WhenSeen({ children }: { children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = box.current;
    if (!el || seen) return;
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) setSeen(true); }, { rootMargin: '200px' });
    io.observe(el);
    return () => io.disconnect();
  }, [seen]);
  return <div ref={box} style={seen ? undefined : { minHeight: 480 }}>{seen && children}</div>;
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


function linkHost(href: string): string {
  try { return new URL(href).hostname.replace(/^www\./, ''); } catch { return href; }
}

/**
 * ►►► **Ein Wert, der nur gelesen wird – die Lese-Form des Feldes** (`form/field`). ◄◄◄
 * Dieselbe Beschriftung wie jedes Feld (13 px, `fg-3`), darunter der Wert wie ein Feld mit
 * `readOnly` (Text ohne Fläche) – so sehen Artikel, Stück, Dokument, Person und Firma gleich
 * aus, ob ein Wert änderbar ist oder nicht. Dazu, was ein Feld nicht kann: Einheit, Festbreite
 * (`mono`), ein Link (`value` oder Host + Pfeil – nur ins Web, sonst Text), ⓘ bei abgeleiteten
 * Werten (`autoHint`).
 */
export function ReadField({ label, value, unit, mono, autoHint, link }: {
  label: string; value?: ReactNode; unit?: string;
  mono?: boolean; autoHint?: string; link?: string;
}) {
  const href = webHref(link);
  return (
    <div className="kt-f">
      <div className="kt-f-h">
        <span className="kt-f-label">{label}</span>
        {autoHint && <InfoHint text={autoHint} />}
      </div>
      {href ? (
        <a href={href} target="_blank" rel="noreferrer" className="kt-read"
          style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: 'var(--accent-ink)' }}>
          {value ?? linkHost(href)} <ExternalLink size={13} />
        </a>
      ) : (
        <div className={mono ? 'kt-read ix-tnum' : 'kt-read'}>
          {value ?? link}{unit && <span className="kt-read-unit">{unit}</span>}
        </div>
      )}
    </div>
  );
}

/** ►►► **Ein Zeichen am Symbol – eine Form für alle.** ◄◄◄ Unten rechts, was der Datensatz
 *  **ist** (eigene Gesellschaft, Abweichung), oben rechts, was **zu tun** ist; ab zehn «9+». */
function IconMark({ corner, size, bg, tip, children, onClick }: {
  corner: 'top' | 'bottom'; size: number; bg: string; tip: string; children: ReactNode;
  /** Klick springt zur Stelle (nur im Kopf). */
  onClick?: () => void;
}) {
  return (
    <span className="tabular-nums" data-tip={tip} aria-label={tip}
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
 *  Abschnitt, am Schritt. Ohne Aufgabe steht nichts da; Hover «Zu tun». **Genommen wird eine Aufgabe
 *  hier, am Datensatz** (Zielbild 7.1 Regel 2, R78): ist eine frei und ich kann sie, steht «Nehmen»
 *  daneben – nie in der Liste des Feeds und nie in «Jetzt». Ist sie meine, steht hier «Loslassen» (B32):
 *  wo ich nehme, lasse ich los – und in «Jetzt». ◄◄◄ */
export function TodoChip({ items, size = 16, take = true }: {
  items: TodoItem[]; size?: number;
  /** `false`: nur das Zeichen – hier lässt sich die Aufgabe nicht erledigen (die eigenen Angaben: im Konto). */
  take?: boolean;
}) {
  if (!items.length) return null;
  const mine = items.find((i) => i.mine);
  const free = mine || !take ? null : items.find((i) => i.offered) ?? null;
  const chip = <TodoMark items={items} size={size} />;
  if (!free && !mine) return chip;
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
      {chip}{free ? <TakeTask taskKey={free.key} /> : <LetGoTask />}
    </span>
  );
}

/** Nur das Zeichen – die Zahl im Rot der Aufgaben, ohne Handlung. */
function TodoMark({ items, size = 16 }: { items: TodoItem[]; size?: number }) {
  const n = items.length;
  const orphan = items.every((i) => i.orphan && !i.mine);
  const style: React.CSSProperties = {
    minWidth: size, height: size, padding: '0 4px', borderRadius: 999, display: 'inline-flex',
    alignItems: 'center', justifyContent: 'center', color: '#fff', letterSpacing: 0, border: 0,
    background: 'var(--inexxio-red)', font: `700 ${Math.round(size * 0.66)}px/1 var(--font-body)`,
  };
  const text = orphan ? '!' : n > 9 ? '9+' : n;
  return <span className="tabular-nums" data-tip={todoTip(items)} aria-label={todoTip(items)} style={style}>{text}</span>;
}

/** «Loslassen» – meine Aufgabe ist wieder frei (`tasks.let_go`); hier und in «Jetzt». */
function LetGoTask() {
  const { busy, run } = useAction();
  return (
    <ActionButton icon={Undo2} label="Loslassen" worded height={26} disabled={busy}
      tip="Die Aufgabe ist wieder frei; deine Zeit läuft danach auf keine Aufgabe."
      onClick={() => void run(() => api.letGo(), tell('Aufgabe', 'Nicht losgelassen'))} />
  );
}

/** «Nehmen» – wer nimmt, hat sie; eine neue ersetzt meine bisherige (`tasks.take`). Am Schritt eines Auftrags, den schon
 *  jemand hat, heisst dasselbe «Mitmachen». Nur am Datensatz. */
export function TakeTask({ taskKey, label = 'Nehmen' }: { taskKey: string; label?: string }) {
  const { busy, run } = useAction();
  return (
    <ActionButton icon={Hand} label={label} worded height={26} disabled={busy}
      onClick={() => void run(() => api.takeTask(taskKey), tell('Aufgabe', 'Nicht genommen'))} />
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
 *  folgt darunter in voller Breite (Dokumente, Website). */
export function SectionSep({ label, jump, icon, anchor }: {
  label: string;
  /** Wie an `Card`: das Symbol auf der Kachelseite, das Sprungziel. */
  icon?: LucideIcon; anchor?: string;
  /** Ein Eintrag der Sprungleiste – wie `Card.jump`. */
  jump?: boolean | string;
}) {
  return (
    <div className="erp-sep" role="separator" aria-label={label} data-todo={anchor}
      data-jump={jump ? (jump === true ? label : jump) : undefined}>
      {icon && <TileIcon icon={icon} />}
      <h2>{label}</h2>
    </div>
  );
}

/**
 * **Das Symbol eines Datensatzes — EINE Komponente für Feed und Detail-Kopf.** Alles aus
 * `TYPE_META`, nur die Grösse variiert; ein Benutzer ist rund. Eine eigene Gesellschaft ist ein
 * Zeichen am Symbol, kein Textlabel.
 */
export function RecordIcon({ type, size, photoUrl, initials, own, todo, onTodo }: {
  type: ErpRecordType;
  size: number;
  photoUrl?: string | null;
  initials?: string;
  /** Eine **unserer** Gesellschaften – ein Zeichen am Symbol, kein Text daneben. */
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
        borderRadius: round ? '50%' : 'var(--r)',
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
 * **Den Datensatz schliessen** – das ✕ oben rechts im Kopf am breiten Bildschirm (am Handy steht «Zurück»). Der
 * Feed setzt es (`detail-pane`); ein zweiter Klick auf die Zeile schliesst weiterhin. Kein Escape: es schlösse
 * eine halb getippte Eingabe mit.
 */
export const DetailClose = createContext<(() => void) | null>(null);

/**
 * **Der EINE Kopf jedes Datensatz-Fensters** – dieselbe Aussage wie im Feed:
 *
 *     [Symbol]  TYP (Eyebrow)
 *               **Name**
 *               Objektnummer · Symbol-Aktionen · Status-Aktionen        [Status rechts]
 */
export function DetailHeader({
  type, photoUrl, initials, todo, title, placeholder = 'Ohne Bezeichnung',
  objectId, objectIdText, objectIdHint, actions, status, right, onBack, children,
}: {
  /** **Der Datensatztyp — und sonst nichts**: Symbol, Farbe und Eyebrow aus `TYPE_META`. */
  type: ErpRecordType;
  /** Rundes Foto statt des Symbol-Kastens (Benutzer). Die Geometrie steht hier. */
  photoUrl?: string | null;
  /** Fällt das Foto weg: Initialen im selben runden Kasten. */
  initials?: string;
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
  /** Rechte Spalte NEBEN dem Status (Speicher-Anzeige). */
  right?: ReactNode;
  onBack?: () => void;
  /** Banner unter der Kopfzeile. */
  children?: ReactNode;
}) {
  const meta = TYPE_META[type];
  const close = useContext(DetailClose);
  return (
    <div className="erp-head" style={DH.head}>
      {/* Das Band ist so hoch wie der Kopf des Feeds (`ERP_HEAD_H`); der Inhalt steht in der Mitte. */}
      <div style={DH.band}>
      {onBack && (
        <button onClick={onBack} className="flex items-center gap-1 text-sm mb-3 md:hidden" style={{ color: 'var(--accent)' }}>
          <ArrowLeft size={15} /> Zurück
        </button>
      )}
      {/* Die Anordnung (Symbol · Eyebrow · Status · Name · Nummer) steht in `globals.css`
          (`.erp-head-top`): schmal bekommt der Name die ganze Breite und bricht um. */}
      <div className="erp-head-top">
        <div className="erp-head-icon">
          <RecordIcon type={type} size={56} photoUrl={photoUrl} initials={initials}
            todo={todo}
            onTodo={todo ? () => jumpToTodo(todo.items) : undefined} />
        </div>
        <div className="erp-head-text">
          <div className="erp-head-eyebrow" style={{ ...DH.eyebrow, color: meta.fg }}>{meta.label}</div>
          <h1 className="erp-head-title" style={{ ...DH.title, ...(title ? null : DH.titleEmpty) }}>{title ?? placeholder}</h1>
          <div className="erp-head-sub" style={DH.sub}>
            <span style={DH.subN} data-tip={objectIdHint} data-tip-pos="bottom">
              {objectIdText ?? formatObjectId(objectId)}
            </span>
            {actions}
          </div>
        </div>
        {(right || status || close) && (
          <div className="erp-head-right">
            {right}
            {/* Etwas grösser als im Feed: eine der drei Hauptaussagen des Kopfs. */}
            {status && <StatusBadge cfg={status} size={11.5} />}
            {close && (
              <button type="button" className="erp-idbtn erp-head-close" aria-label="Schliessen" data-tip="Schliessen"
                data-tip-pos="bottom" onClick={close}><X size={16} aria-hidden /></button>
            )}
          </div>
        )}
      </div>
      {children}
      </div>
      {/* Der Platz der Sprungleiste – `RecordPane` legt sie hierher; leer nimmt er keinen Raum. */}
      <div className="erp-head-jump" />
    </div>
  );
}

/** Status-Aktion in der Kopf-Aktionszeile – **exakt so hoch wie die 28-px-Symbolknöpfe**,
 *  damit die Zeile nicht springt. */
export function HeaderAction({ label, hint, disabled, onClick }: {
  label: string; hint?: string; disabled?: boolean; onClick: () => void;
}) {
  return (
    <button type="button"
      className="erp-actbtn erp-actbtn-primary"
      style={{ height: 28, padding: '0 12px', fontSize: 12 }}
      data-tip={hint} data-tip-pos="bottom"
      disabled={disabled} onClick={onClick}>
      {label}
    </button>
  );
}

const DH: Record<string, React.CSSProperties> = {
  head: {
    // Weiss mit Haarlinie; der unterstrichene Eintrag der Sprungleiste liegt auf dieser Linie.
    // So hoch wie der Kopf des Feeds – mit oder ohne Sprungleiste (sie steht unten im Kopf).
    padding: '0 clamp(16px, 4vw, 32px)', borderBottom: '1px solid var(--border-1)',
    background: 'var(--bg-1)', flexShrink: 0, minHeight: ERP_HEAD_H, boxSizing: 'border-box',
    display: 'flex', flexDirection: 'column',
  },
  band: {
    flex: 1, padding: '14px 0', boxSizing: 'border-box',
    display: 'flex', flexDirection: 'column', justifyContent: 'center',
  },
  eyebrow: {
    font: 'var(--overline)', letterSpacing: 'var(--tracking-overline)',
    // Die Farbe ist die der Datensatz-Art (`TYPE_META.fg`) – Rot steht nie in einer Überschrift.
    textTransform: 'uppercase',
  },
  title: {
    // **Einzelangaben, KEINE `font`-Kurzschreibweise**: fällt die Überschreibung `titleEmpty`
    // weg, setzt React die Longhand auf `''` – aus einer Kurzschreibweise käme der Wert nicht zurück.
    fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 26,
    letterSpacing: '-.03em', margin: 0, lineHeight: 1.05, color: 'var(--fg-1)',
  },
  titleEmpty: { color: 'var(--fg-4)', fontStyle: 'italic', fontWeight: 700 },
  sub: { display: 'flex', alignItems: 'center', gap: 9, flexWrap: 'wrap', minWidth: 0 },
  subN: { fontFamily: 'var(--font-mono)', fontVariantNumeric: 'tabular-nums', color: 'var(--fg-3)', fontSize: 13 },
};
