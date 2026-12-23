'use client';

/**
 * **Weltkarte der Gebietsaufteilung** (ADR 006, die eine Karte `geo-map.tsx`): jedes Land in der
 * Farbe der Gesellschaft, die es fakturiert; ein Klick wählt seine Region. Jede Region
 * gehört **genau EINER** Gesellschaft, nicht zugewiesene dem **Betreiber**. Ein Land kann
 * abweichen (Land ≻ Region ≻ Betreiber); Ausnahme ist **abgeleitet**, kein Flag.
 *
 * Bedienung: Region wählen – auf der Karte oder als Knopf darunter (Finger, Tastatur) → Gesellschaft wählen, gleich
 * darunter und nie über der Karte; die ohnehin zuständige setzt zurück. Namen stehen auf der Karte, sobald sie Platz haben.
 * `highlight` hebt die Gebiete der geöffneten Gesellschaft hervor. Ländernamen aus
 * `Intl.DisplayNames`.
 */

import { Fragment, useCallback, useEffect, useMemo, useState } from 'react';
import { Globe2, Check, Plus, X } from 'lucide-react';
import { api } from '@/lib/api';
import type { TerritoryMap as TerritoryMapData } from '@/types';
import { GeoMap, WORLD } from '@/components/erp/geo-map';
import { Skeleton } from './skeleton';
import { errorText, useAction } from '@/lib/use-action';
import { ErrorText } from '@/components/erp/hints';
import { ActionButton, Steady } from '@/components/erp/ui/action';
import { Field } from '@/components/form/field';
import { SEP } from '@/lib/words';

// Kategoriale Identitäts-Farben (KEINE Ampel): Farbe = «welche Gesellschaft». Zwei Stärken
// je Ton: `dot` (Punkt) und `land` (Landfläche).
const OPERATOR_TONE = { dot: '#A65A3C', land: '#D9B09C' };
const TONES = [
  { dot: '#0F766E', land: '#8FC9C1' },  // Teal
  { dot: '#6D28D9', land: '#B9A2E8' },  // Violett
  { dot: '#B45309', land: '#E0B37A' },  // Amber
  { dot: '#BE123C', land: '#E79FAF' },  // Rosé
  { dot: '#0369A1', land: '#8FBBDC' },  // Blau
  { dot: '#4D7C0F', land: '#AFCD86' },  // Limette
];

/** Ländername in Deutsch – aus der eingebauten `Intl.DisplayNames`; Rückfall auf den Code. */
function countryLabel(code: string, dn: Intl.DisplayNames | null): string {
  try { return dn?.of(code) ?? code; } catch { return code; }
}

export function TerritoryMap({ highlight, embedded }: { highlight?: number | null; embedded?: boolean }) {
  const [data, setData] = useState<TerritoryMapData | null>(null);
  const { busy, error, setError, run } = useAction('Zuweisung fehlgeschlagen');
  const [selected, setSelected] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [query, setQuery] = useState('');

  const displayNames = useMemo(() => {
    try { return new Intl.DisplayNames(['de'], { type: 'region' }); } catch { return null; }
  }, []);

  const load = useCallback(async () => {
    try { setData(await api.getTerritories()); }
    catch (e) { setError(errorText(e, 'Fehler beim Laden')); }
  }, [setError]);
  useEffect(() => { load(); }, [load]);

  const assign = useCallback(async (area: string, companyObjectId: number | null) => {
    if (busy) return;
    await run(async () => { setData(await api.assignTerritory(area, companyObjectId)); setSelected(null); });
  }, [busy, run]);

  if (error && !data) return <ErrorText msg={error} />;
  if (!data) return <Skeleton block={240} label="Gebietskarte wird geladen" style={{ padding: 16 }} />;

  const operatorId = data.operator_object_id ?? null;
  // Ton je Gesellschaft: Betreiber = warmer Grundton, sonst stabil nach Reihenfolge.
  const nonOp = data.companies.filter((c) => c.object_id !== operatorId);
  const toneOf = (objId: number | null | undefined) => {
    if (objId == null || objId === operatorId) return OPERATOR_TONE;
    const idx = nonOp.findIndex((c) => c.object_id === objId);
    return TONES[idx % TONES.length] ?? OPERATOR_TONE;
  };
  const nameOf = (objId: number | null | undefined) =>
    data.companies.find((c) => c.object_id === objId)?.name
    ?? data.companies.find((c) => c.object_id === operatorId)?.name ?? 'Betreiber';

  // Ein Land ist eine **Ausnahme**, wenn sein Besitzer von dem seiner Region abweicht.
  const regionOwner = (code: string) => data.regions.find((r) => r.code === code)?.company_object_id ?? null;
  const countries = data.countries ?? [];
  // Jedes Land mit Region und seinem Besitzer (Land ≻ Region ≻ Betreiber, vom Server).
  const byCountry = Object.fromEntries(countries.map((c) => [c.code, c]));
  const exceptions = countries.filter((c) => c.company_object_id !== regionOwner(c.region));
  const named = countries
    .map((c) => ({ ...c, label: countryLabel(c.code, displayNames) }))
    .sort((a, b) => a.label.localeCompare(b.label, 'de'));
  const q = query.trim().toLowerCase();
  const candidates = (q
    ? named.filter((c) => c.label.toLowerCase().includes(q) || c.code.toLowerCase() === q)
    : named
  ).slice(0, 8);

  // Beschriftung des Auswahl-Panels: Region ODER Land (dieselbe Zuweisung, ein Panel).
  const selRegion = selected ? data.regions.find((r) => r.code === selected) : undefined;
  const selCountry = selected && !selRegion ? countries.find((c) => c.code === selected) : undefined;
  const selLabel = selRegion?.label ?? (selCountry ? countryLabel(selCountry.code, displayNames) : '');
  const selOwner = selRegion?.company_object_id ?? selCountry?.company_object_id ?? null;
  const choose = (area: string | null) => { setSelected(area); setAdding(false); setQuery(''); };
  const regionExceptions = selRegion ? exceptions.filter((c) => c.region === selRegion.code) : [];

  // Die Zuweisung – gleich unter der gewählten Region, über die ganze Breite.
  const setting = selected && (
    <div className="erp-terr-set" role="group" aria-label={`${selLabel}: wer fakturiert`}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <b style={{ flex: 1, fontSize: 15, fontWeight: 600 }}>{selLabel}</b>
        <button type="button" className="erp-terr-x" onClick={() => choose(null)} aria-label={`${selLabel} schliessen`}>
          <X size={16} aria-hidden />
        </button>
      </div>
      <div className="erp-terr-list">
        {data.companies.map((c) => {
          const cur = selOwner === c.object_id;
          return (
            <button key={c.object_id} type="button" className="erp-terr-pick" aria-pressed={cur} disabled={busy}
              onClick={() => assign(selected, c.object_id)}>
              <i style={{ background: toneOf(c.object_id).dot }} />
              <span><b>{c.name}</b></span>
              {cur && <Check size={15} aria-hidden />}
            </button>
          );
        })}
      </div>

      {/* Ausnahmen – nur, was tatsächlich abweicht. */}
      {regionExceptions.map((c) => (
        <div key={c.code} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <button type="button" className="erp-terr-pick" style={{ flex: 1 }} onClick={() => choose(c.code)}>
            <i style={{ background: toneOf(c.company_object_id).dot }} />
            <span><b>{countryLabel(c.code, displayNames)}</b>{nameOf(c.company_object_id)}</span>
          </button>
          <button type="button" className="erp-terr-x" disabled={busy} onClick={() => assign(c.code, regionOwner(c.region))}
            aria-label={`Ausnahme ${countryLabel(c.code, displayNames)} entfernen`} data-tip="Ausnahme entfernen – folgt wieder der Region">
            <X size={15} aria-hidden />
          </button>
        </div>
      ))}
      {selRegion && (adding ? (
        <>
          <Field name="territory-country" label="Land suchen" value={query} onChange={setQuery} autoFocus />
          <div className="erp-terr-list">
            {candidates.map((c) => (
              <button key={c.code} type="button" className="erp-terr-pick" onClick={() => choose(c.code)}><span><b>{c.label}</b></span></button>
            ))}
          </div>
        </>
      ) : (
        <Steady><ActionButton icon={Plus} label="Ausnahme für ein Land" worded onClick={() => setAdding(true)} /></Steady>
      ))}
    </div>
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Eigener Titel nur ausserhalb einer Sektion (`embedded`). */}
      {!embedded && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Globe2 size={16} style={{ color: 'var(--fg-3)' }} />
          <span className="ix-micro is-quiet">
            Gebiete – wer fakturiert welche Region
          </span>
        </div>
      )}

      <div className="erp-terr">
        <GeoMap label="Weltkarte der Gebietsaufteilung"
          onSelect={(code) => {
            const region = byCountry[code]?.region;
            if (region) choose(selected === region ? null : region);
          }}
          // Das Gewählte ist satt. Ist eine Gesellschaft geöffnet, treten die Gebiete der anderen zurück.
          fill={(code) => {
            const c = byCountry[code];
            if (!c) return 'var(--bg-4)';
            const tone = toneOf(c.company_object_id);
            if (selected === c.region || selected === code) return tone.dot;
            return highlight != null && c.company_object_id !== highlight
              ? `color-mix(in srgb, ${tone.land} 40%, var(--map-gap))` : tone.land;
          }}
          tip={(code) => (byCountry[code]
            ? `${countryLabel(code, displayNames)}${SEP}${nameOf(byCountry[code].company_object_id)}`
            : countryLabel(code, displayNames))} />
        {data.regions.map((r) => {
          const at = WORLD.anchors[r.code];
          return at && (
            <span key={r.code} aria-hidden className="erp-terr-name" data-on={selected === r.code ? '' : undefined}
              style={{ left: `${(at[0] / WORLD.w) * 100}%`, top: `${(at[1] / WORLD.h) * 100}%` }}>{r.label}</span>
          );
        })}
      </div>

      {/* Wer wie viele Länder fakturiert. */}
      <ul className="erp-terr-key">
        {data.companies.map((c) => {
          const count = countries.filter((x) => (x.company_object_id ?? operatorId) === c.object_id).length;
          return (
            <li key={c.object_id}>
              <i style={{ background: toneOf(c.object_id).land }} />{c.name}
              <span>{count} {count === 1 ? 'Land' : 'Länder'}</span>
            </li>
          );
        })}
      </ul>

      <div className="erp-terr-list" role="group" aria-label="Region wählen">
        {data.regions.map((r) => {
          const exc = exceptions.filter((c) => c.region === r.code).length;
          const on = selected === r.code || selCountry?.region === r.code;
          return (
            <Fragment key={r.code}>
              <button type="button" aria-expanded={on} className="erp-terr-pick" onClick={() => choose(selected === r.code ? null : r.code)}>
                <i style={{ background: toneOf(r.company_object_id).dot }} />
                <span><b>{r.label}</b>{nameOf(r.company_object_id)}{exc ? `, ${exc} Ausnahme${exc === 1 ? '' : 'n'}` : ''}</span>
              </button>
              {on && setting}
            </Fragment>
          );
        })}
      </div>

      {error && <ErrorText msg={error} />}
    </div>
  );
}
