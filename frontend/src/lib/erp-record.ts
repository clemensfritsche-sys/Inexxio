import { Users, Building2, FileText, Workflow, ClipboardList, Package, Box } from 'lucide-react';
import type { ElementType } from 'react';
import type { ErpRecordType } from '@/types';

/**
 * EINE Quelle der Wahrheit für die visuelle Identität jedes ERP-Datensatztyps: Symbol und
 * **Art-Farbe** (Tokens `--type-*` im Design System, `colors_and_type.css`). Die Farbe steht nur
 * noch bei «Neu anlegen» im «+»; in Liste und Kopf sind die Symbole schwarz. Rot bleibt für «zu tun».
 */
interface TypeMeta {
  label: string;
  /** Mehrere davon – der Filter der Liste. */
  many: string;
  icon: ElementType;
  /** Heller Ton: Füllung des Symbols. */
  bg: string;
  /** Die Farbe des Symbols. */
  fg: string;
}

export const TYPE_META: Record<ErpRecordType, TypeMeta> = {
  user:             { label: 'Benutzer',    many: 'Benutzer',    icon: Users,         bg: 'var(--type-user-bg)',     fg: 'var(--type-user)' },
  organization:     { label: 'Unternehmen', many: 'Unternehmen', icon: Building2,     bg: 'var(--type-company-bg)',  fg: 'var(--type-company)' },
  // Jede freigegebene Datei (`services/documents`).
  document:         { label: 'Dokument',    many: 'Dokumente',   icon: FileText,      bg: 'var(--type-document-bg)', fg: 'var(--type-document)' },
  // Neubau E2: so machen wir es immer (Start · Schritte · Schluss), und einmal danach.
  template:         { label: 'Vorlage',     many: 'Vorlagen',    icon: Workflow,      bg: 'var(--type-template-bg)', fg: 'var(--type-template)' },
  order:            { label: 'Auftrag',     many: 'Aufträge',    icon: ClipboardList, bg: 'var(--type-order-bg)',    fg: 'var(--type-order)' },
  // Neubau E8: was wir bauen, kaufen oder nutzen – mit Fassungen.
  article:          { label: 'Artikel',     many: 'Artikel',     icon: Package,       bg: 'var(--type-article-bg)',  fg: 'var(--type-article)' },
  // Neubau E9: ein Ding mit eigener Nummer – kein Eintrag im Feed, erreicht über Artikel, Auftrag und Scan.
  piece:            { label: 'Stück',       many: 'Stücke',      icon: Box,           bg: 'var(--type-piece-bg)',    fg: 'var(--type-piece)' },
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
