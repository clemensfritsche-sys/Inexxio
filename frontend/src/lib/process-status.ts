import { Ban, CheckCircle2, Clock, AlertTriangle, Handshake, Lock, Puzzle, Trash2, XCircle } from 'lucide-react';
import { TONE, type StatusCfg } from '@/lib/status-tone';
import { STATUS_CATALOG, type Status } from '@/lib/status-catalog';
import { lookup } from '@/lib/vocab';

/**
 * **Die Anzeige eines Status — was der Katalog nicht sagen kann.**
 *
 * Beschriftung, Ampelton, Achsen und Bestands-Zugehörigkeit stehen in
 * `lib/status-catalog.ts`, und die Datei ist **generiert** aus
 * `backend/app/domain/statuses.py`. Hier bleibt genau das, was aus dem Fachmodell nicht
 * kommen kann: das **Symbol** – eine Gestaltungsfrage – und die Auflösung zur
 * Anzeige-Konfiguration.
 *
 * Vorher stand die ganze Liste hier ein zweites Mal, von Hand gepflegt. Ein neuer Status
 * kostete zwei Einträge; ein Test verglich sie, verhinderte das Auseinanderlaufen aber
 * nicht – er meldete es erst hinterher. Jetzt kostet er **einen**.
 *
 * Farbe hängt am **Status**, nie an der Position im Fluss (PROCESS_CORE.md §5.3): der
 * Katalog nennt den Ton, die Tokens die Farbe. Es gibt hier keine Farblogik in
 * einzelnen Komponenten — wer einen Status anzeigt, liest `statusCfg`.
 */

export {
  FREIGEGEBEN, IM_PROZESS, GESPERRT, VERSCHROTTET, ABGESCHLOSSEN, ABGEBROCHEN, INAKTIV,
  STATUS_CATALOG, STATUS_VALUES,
  UNIT_STATUSES, ORDER_STATUSES, ARTICLE_STATUSES,
  START_BEFORE, START_AFTER, END_BEFORE,
  type StatusTone, type StockKind, type StatusEntry,
} from '@/lib/status-catalog';

/**
 * Symbol je Status. **Das Einzige, was hier von Hand steht** – getippt gegen die generierten
 * Werte (`Record<Status, …>`): ein neuer Status im Backend ist hier ein Typfehler, bis er sein
 * Symbol hat.
 */
const ICONS: Record<Status, StatusCfg['icon']> = {
  freigegeben: CheckCircle2,
  im_prozess: Clock,
  gesperrt: Lock,
  verbaut: Puzzle,
  verkauft: Handshake,
  verschrottet: Trash2,
  abgeschlossen: CheckCircle2,
  abgebrochen: XCircle,
  inaktiv: Ban,
  unterschrift_angefragt: Clock,
  abgelehnt: XCircle,
  geloescht: Trash2,
};

const CFG: Record<string, StatusCfg> = Object.fromEntries(
  STATUS_CATALOG.map((s) => [
    s.value,
    { label: s.label, ...TONE[s.tone], icon: lookup(ICONS, s.value) ?? CheckCircle2 },
  ]),
);

/**
 * Anzeige eines Status. Ein unbekannter Wert wird **rot gemeldet**, nicht schöngefärbt:
 * er dürfte nicht existieren, und eine Anzeige, die ihn wie einen normalen Zustand
 * malt, verbirgt genau den Fehler, den man sehen müsste.
 */
export function statusCfg(status: string): StatusCfg {
  return CFG[status] ?? {
    label: status,
    ...TONE.danger,
    icon: AlertTriangle,
  };
}

export function statusLabel(status: string): string {
  return statusCfg(status).label;
}

/**
 * **Ist dieser Zustand endgültig?** — die eine Frage, aus der die Selektion folgt.
 *
 * Sie kommt aus dem **generierten** Katalog (`StatusEntry.terminal`), also aus derselben
 * Zeile wie im Backend. Die Oberfläche zählt hier keinen Status auf; ein künftiger
 * Endzustand wirkt ohne eine Zeile Code.
 *
 * Ein unbekannter Wert ist **nicht** terminal – gleiche Vorsicht wie im Backend
 * (`statuses.is_terminal`): ein Tippfehler in den Daten darf keine Sperre sein, die
 * niemand mehr aufheben kann. Er wird gemeldet, nicht eingemauert.
 */
function isTerminal(status: string | null | undefined): boolean {
  return CATALOG_BY_VALUE[status ?? '']?.terminal ?? false;
}

/**
 * **Darf ein Auftrag ein Stück in diesem Zustand greifen?** – die Umkehrung, abgeleitet.
 *
 * Kein zweites Feld: `is_selectable` im Backend ist ebenfalls `not terminal`. Aus dieser
 * einen Eigenschaft folgt der Abweichungstrigger, die Vorselektion und die Ablehnung.
 */
export function isPickable(status: string | null | undefined): boolean {
  return !isTerminal(status);
}

const CATALOG_BY_VALUE = Object.fromEntries(
  STATUS_CATALOG.map((s) => [s.value, s]),
);
