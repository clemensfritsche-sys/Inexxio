import { Users, Building2, FileText, Workflow, ClipboardList, Package, Box, type LucideIcon } from 'lucide-react';
import type { ErpRecordType } from '@/types';

/**
 * EINE Quelle der Wahrheit für die visuelle Identität jedes ERP-Datensatztyps: Symbol und
 * Wort. Eine eigene Farbe hat keiner – die Symbole sind überall schwarz (oder weiss auf Schwarz).
 */
interface TypeMeta {
  label: string;
  /** Mehrere davon – der Filter der Liste. */
  many: string;
  icon: LucideIcon;
}

export const TYPE_META: Record<ErpRecordType, TypeMeta> = {
  user:             { label: 'Benutzer',    many: 'Benutzer',    icon: Users },
  organization:     { label: 'Unternehmen', many: 'Unternehmen', icon: Building2 },
  // Jede freigegebene Datei (`services/documents`).
  document:         { label: 'Dokument',    many: 'Dokumente',   icon: FileText },
  // Neubau E2: so machen wir es immer (Start · Schritte · Schluss), und einmal danach.
  template:         { label: 'Vorlage',     many: 'Vorlagen',    icon: Workflow },
  order:            { label: 'Auftrag',     many: 'Aufträge',    icon: ClipboardList },
  // Neubau E8: was wir bauen, kaufen oder nutzen – mit Fassungen.
  article:          { label: 'Artikel',     many: 'Artikel',     icon: Package },
  // Neubau E9: ein Ding mit eigener Nummer – kein Eintrag im Feed, erreicht über Artikel, Auftrag und Scan.
  piece:            { label: 'Stück',       many: 'Stücke',      icon: Box },
};

/**
 * **Ein Scan sucht einen Datensatz – also trägt er dessen Symbol**.
 *
 * `ScanKind` ist die Sicht des Scanners auf einen Typ, `ErpRecordType` die des ERP; wo
 * beide dasselbe meinen, steht es hier – an EINER Stelle, neben der Zuordnung selbst.
 * `object` bleibt ohne Eintrag: es ist kein Datensatztyp, und ein ausgeliehenes Symbol wäre
 * eine Behauptung.
 */
export const SCAN_RECORD_TYPE: Record<string, ErpRecordType> = {
  user: 'user',
  company: 'organization',
};

// 'organization' sieht jedes Personal (displayCount blendet 0-Zähler aus).
export const FILTER_TYPES: ErpRecordType[] = [
  'order', 'user', 'organization', 'document', 'template', 'article',
];
