'use client';

import { useCallback, useRef } from 'react';
import { useQuery } from '@tanstack/react-query';
import { qk } from '@/lib/queries';
import { ArrowUpRight, ScanLine } from 'lucide-react';
import { useErpNav } from '@/components/erp/obj-id';
import { SearchSelect, optionText, type SelectOption } from '@/components/erp/search-select';
import { useScan } from '@/components/scan/scan-provider';
import { LOOKUP_HINT, lookupHint, type ScanKind } from '@/lib/scan';
import { formatObjectId } from '@/lib/utils';
import { tell } from '@/lib/notice';

/** Der Datensatz, der gilt, solange nichts gewählt ist. */
type Meant = { object_id: number; name?: string | null; nr?: string };

/** **Die Form, in der ein Datensatz genannt wird** – die der API (`object_id`); ein anders
 *  benanntes Namensfeld reicht der Aufrufer in `find` als `name` durch. */
interface ObjectOption {
  object_id: number;
  /** Wie der Datensatz heisst – **ohne** Nummer, die setzt dieses Feld davor. */
  name: string;
  /** Ist eine bestimmte **Fassung** gemeint, ihre Nummer mit Strich («100000202-2», `version_nr`
   *  vom Server, R4) – sie steht dann statt der blossen Objektnummer. */
  nr?: string;
}

/**
 * **Das eine Referenzfeld: «welchen Datensatz meinst du?»** – gebaut auf `SearchSelect`.
 * Tippen sucht auf dem **Server** (Nummer oder Name, `services/lookup`), die **Kamera** sitzt
 * im Feld (`SearchSelect.action`); beide führen zur selben Wahl. Der Scanner ist dasselbe
 * Feld, nur gross (Platzhalter {@link LOOKUP_HINT}, Zeilenform, «nichts»-Zeile).
 *
 * Das Feld hält keinen eigenen Zustand: `value` ist die Nummer, `selected` der bekannte
 * Datensatz dazu. ►► **Kennt der Aufrufer ihn nicht** (vorausgefüllt aus einem Vorschlag, aus der
 * Adresse, aus einem Entwurf), fragt das Feld seine eigene Suche nach der Nummer – dieselbe wie
 * beim Tippen und Scannen. So steht jede Nummer mit ihrem Namen da, gleich woher sie kam. ◄◄
 */
export function ObjectSelect<T extends ObjectOption>({
  label, value, selected, onChange, find, kind, placeholder, emptyOption, required,
  scanLabel, disabled, error, opens = false,
}: {
  label?: string;
  /** Objektnummer des gewählten Datensatzes – `null`, solange keiner gewählt ist. */
  value: number | null;
  /** Der gewählte Datensatz, soweit bekannt. Fehlt er, steht nur die Nummer da – nie ein
   *  erfundener Name. */
  selected?: T | null;
  onChange: (objectId: number | null, option: T | null) => void;
  /** **Worin gesucht wird.** Der Aufrufer besitzt die Suche – dieses Feld baut keine zweite. */
  find: (query: string) => Promise<T[]>;
  /** Erwarteter Objekttyp → Symbol im Scanner. */
  kind?: ScanKind;
  placeholder?: string;
  /**
   * **Was gilt, wenn nichts gewählt ist** – steht als Zeile in der Liste. Ein **Wort**, wo wirklich nichts gemeint ist
   * («Keine») oder eine Regel («Nach der Ware verteilt»). Ist ein **Datensatz** gemeint (unsere Gesellschaft, dieser
   * Auftrag), er selbst: das Feld zeigt ihn mit Nummer und Name, und wer ihn wählt oder scannt, wählt «leer» – nach
   * aussen bleibt der Wert `null` (Wächter `scripts/reference-field.test.mjs`).
   */
  emptyOption?: string | Meant | null;
  required?: boolean;
  /** Was der Scanner im Zielrahmen nennt – die **Sorte**, nie eine Nummer. */
  scanLabel?: string;
  disabled?: boolean;
  /** Der Satz des Servers zu diesem Feld (`ApiError.fields`) – er steht hier, nicht unter dem Formular (B6). */
  error?: string | null;
  /** Der genannte Datensatz lässt sich vom Feld aus öffnen – nur an einem gespeicherten Datensatz (in einer Eingabe ginge sie verloren). */
  opens?: boolean;
}) {
  const nav = useErpNav();
  const meant = typeof emptyOption === 'object' ? emptyOption : null;
  const word = typeof emptyOption === 'string' ? emptyOption : undefined;
  const scan = useScan();
  // Die Nummer ohne bekannten Datensatz: einmal über die eigene Suche benennen.
  const unnamed = value != null && selected?.object_id !== value ? value : null;
  const named = useQuery({
    queryKey: qk.catalog('object-name', kind ?? '', label ?? '', unnamed),
    queryFn: () => find(String(unnamed)).then((rows) => rows.find((o) => o.object_id === unnamed) ?? null),
    enabled: unnamed != null,
    staleTime: Infinity,
    meta: { what: 'Name des Datensatzes' },
  });
  const known = selected?.object_id === value ? selected : named.data ?? null;

  // Nummer und Name getrennt übergeben, damit `SearchSelect` sie auszeichnen kann.
  const row = (o: ObjectOption | Meant): SelectOption => ({
    value: String(o.object_id),
    label: o.nr ?? formatObjectId(o.object_id),
    name: o.name || undefined,
  });

  // Was gerade in der Liste steht, damit ein Klick die volle Option mitgibt (ein `ref`:
  // nur beim Klick gelesen, nie gerendert).
  const shown = useRef<T[]>([]);

  const search = useCallback(
    (q: string) => find(q).then((rows) => {
      shown.current = rows;
      return rows.map(row);
    }),
    [find],
  );

  /** Der gemeinte Datensatz IST «leer» – beim Tippen wie beim Scannen. */
  function choose(id: number, option: T | null) {
    if (id === meant?.object_id) onChange(null, null);
    else onChange(id, option);
  }

  function pick(v: string) {
    if (!v) { onChange(null, null); return; }
    const id = Number(v);
    choose(id, shown.current.find((o) => o.object_id === id) ?? null);
  }

  /** **Der Scanner ist dieses Feld, nur gross**: dieselbe Suche, Existenzprüfung und «nichts»-Zeile. */
  function openScanner() {
    scan({
      steps: [{
        label: scanLabel ?? label ?? 'Objekt',
        kind,
        suggest: (q: string) => find(q)
          .then((rows) => rows.map((o) => ({ objectId: o.object_id, label: o.nr ? `${o.nr} ${o.name}` : o.name }))),
        // Was es nicht gibt, kommt nicht durch.
        exists: (id: number) => find(String(id))
          .then((rows) => rows.some((o) => o.object_id === id)),
        emptyOption: emptyOption ? { label: word ?? optionText(row(meant!)), pick: () => onChange(null, null) } : undefined,
      }],
      onComplete: (ids) => {
        const id = ids[0];
        if (id == null) return;
        find(String(id))
          .then((rows) => choose(id, rows.find((o) => o.object_id === id) ?? null))
          .catch((e: unknown) => { tell('Name des Datensatzes')(e); choose(id, null); });
      },
    });
  }

  // Was das Feld nennt: das Gewählte, sonst der gemeinte Datensatz.
  const target = value ?? meant?.object_id ?? null;
  return (
    <SearchSelect
      label={label}
      error={error}
      disabled={disabled}
      required={required}
      value={target == null ? '' : String(target)}
      aside={opens && nav && target != null ? (
        <button type="button" className="erp-linkbtn" aria-label="Datensatz öffnen" data-tip="Datensatz öffnen"
          onClick={() => nav(target)}><ArrowUpRight size={14} /></button>) : undefined}
      onChange={pick}
      options={[...(known ? [row(known)] : value != null ? [{ value: String(value), label: formatObjectId(value) }] : []),
        ...(meant && meant.object_id !== value ? [row(meant)] : [])]}
      search={search}
      emptyOption={word}
      // ►►► **Die Sorte steht GENAU EINMAL** ◄◄◄ – in der Beschriftung, sonst im Platzhalter.
      placeholder={placeholder ?? (label ? LOOKUP_HINT : lookupHint(scanLabel))}
      action={{
        icon: <ScanLine size={15} />,
        label: 'Scannen',
        onClick: openScanner,
      }}
    />
  );
}
